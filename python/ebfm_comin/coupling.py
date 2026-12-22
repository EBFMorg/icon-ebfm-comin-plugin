# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""The plugin's coupling to EBFM through YAC.

The only module of the plugin that imports `yac`, and the only place where
EBFM's fields are named; `icon` is the only module that imports `comin`.

ICON runs the definition phase of YAC, so `Coupling` has one stage per ComIn
entry point:

| stage             | entry point                            |
| ----------------- | -------------------------------------- |
| `Coupling(...)`   | `EP_ATM_CPL_DEFCOMP_BEFORE`            |
| `Coupling.define` | `EP_ATM_CPL_DEFCOMP_AFTER`             |
| `Coupling.check`  | `EP_ATM_CPL_ENDDEF_AFTER`              |
| `Coupling.send`   | `EP_ATM_INTEGRATE_AFTER`               |

The component is registered before ICON defines its own components, because
that definition ends the registration of components. The plugin works on
ICON's own YAC instance, so the `yac` Python bindings must resolve to the same
shared YAC library as ICON. Needs YAC 3.22 or newer.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, fields
from datetime import datetime, timedelta, timezone

import numpy as np

import yac

_logger = logging.getLogger(__name__)

#: The plugin's YAC component, as coupling configurations name it
COMPONENT_NAME = "ebfm_comin"

#: ICON's grid and the points on it the plugin's fields live on
#: (`mo_coupling_utils.f90`)
ICON_GRID_NAME = "icon_atmos_grid"
ICON_CELL_POINTS_NAME = "cell_centers"


class CouplingError(Exception):
    """The coupled system cannot run as configured.

    Raised, never caught by the plugin. Leaving a ComIn callback, it ends the
    run through ICON's abort.
    """


def parse_datetime(text: str) -> datetime:
    """An ISO 8601 date and time as a naive `datetime` in UTC.

    ICON and YAC both write UTC, one with and one without a zone designator;
    without this they would not compare equal.
    """
    value = datetime.fromisoformat(text)
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


@dataclass(frozen=True)
class AtmosphereForcing:
    """ICON's state at the end of one time step, as EBFM is forced with it.

    Every array is shaped `(cells,)`, one value per cell of this process,
    halo included. The field names are those of the coupling.
    """

    #: Air temperature at 2 m, in K
    tas: np.ndarray
    #: Snowfall flux at the surface, in kg m-2 s-1
    pr_snow: np.ndarray
    #: Rainfall flux at the surface, in kg m-2 s-1
    pr: np.ndarray
    #: Wind speed at 10 m, in m s-1
    sfcwind: np.ndarray
    #: Downwelling shortwave radiation at the surface, in W m-2
    rsds: np.ndarray
    #: Downwelling longwave radiation at the surface, in W m-2
    rlds: np.ndarray
    #: Total cloud cover, as a fraction
    clt: np.ndarray
    #: Surface air pressure, in Pa
    sfcpres: np.ndarray
    #: Specific humidity at 2 m, in kg kg-1
    huss: np.ndarray


#: Units and CF standard name of every field of `AtmosphereForcing`
FIELD_CONVENTIONS = {
    "tas": ("K", "air_temperature"),
    "pr_snow": ("kg m-2 s-1", "snowfall_flux"),
    "pr": ("kg m-2 s-1", "rainfall_flux"),
    "sfcwind": ("m s-1", "wind_speed"),
    "rsds": ("W m-2", "surface_downwelling_shortwave_flux_in_air"),
    "rlds": ("W m-2", "surface_downwelling_longwave_flux_in_air"),
    "clt": ("1", "cloud_area_fraction"),
    "sfcpres": ("Pa", "surface_air_pressure"),
    "huss": ("kg kg-1", "specific_humidity"),
}

FIELD_NAMES = tuple(field.name for field in fields(AtmosphereForcing))
assert set(FIELD_NAMES) == set(FIELD_CONVENTIONS)


class Coupling:
    """The plugin's coupling to EBFM, for the duration of an ICON run."""

    def __init__(self, instance_id: int):
        """Register the plugin's component with the YAC instance ICON
        initialised (`instance_id`, -1 if none)."""
        if instance_id < 0:
            raise CouplingError(
                f"[{COMPONENT_NAME}] ICON has not initialised YAC; set one of "
                "the coupled_to_* switches in coupling_mode_nml "
                "(coupled_to_output needs no partner)")
        self._instance = yac.YAC.from_id(instance_id)
        self._comp = self._instance.predef_comp(COMPONENT_NAME)
        self._fields: dict[str, yac.Field] = {}
        self._coupled: dict[str, yac.Field] = {}

    def _error(self, message: str) -> CouplingError:
        return CouplingError(f"[{COMPONENT_NAME}] configuration: {message}")

    def _log(self, message: str) -> None:
        """Report something, once for the component rather than per process.
        """
        if self._comp.rank == 0:
            _logger.info("[%s] %s", COMPONENT_NAME, message)

    def define(self, num_cells: int, timestep: timedelta) -> None:
        """Define one field per entry of `AtmosphereForcing` on ICON's cell
        points, put every ICON time step.

        `num_cells` is the number of cells of this process, halo included.
        """
        # YAC aborts itself if ICON defined no such grid or points. Its list of
        # grid names is no test for that: before the definitions are
        # synchronised it holds only the grids the configuration names.
        points = self._instance.get_grid(ICON_GRID_NAME).get_points(
            yac.Location.CELL, ICON_CELL_POINTS_NAME)
        if points.size != num_cells:
            raise self._error(
                f"{ICON_GRID_NAME}/{ICON_CELL_POINTS_NAME} has {points.size} "
                f"points on this process where ICON has {num_cells} cells")
        seconds = timestep.total_seconds()
        if seconds <= 0 or seconds != int(seconds):
            raise self._error(
                f"ICON's time step {timestep} is not a positive whole number "
                "of seconds")
        for name, (units, standard_name) in FIELD_CONVENTIONS.items():
            self._fields[name] = yac.Field.create(
                name, self._comp, points, 1, str(int(seconds)),
                yac.TimeUnit.SECOND)
            # The bindings take the metadata as bytes and every name as str.
            self._instance.def_field_metadata(
                COMPONENT_NAME, ICON_GRID_NAME, name,
                f"units: {units}\nstandard_name: {standard_name}".encode())
        self._log(f"fields defined on {ICON_GRID_NAME}/{ICON_CELL_POINTS_NAME}"
                  f", time step {timestep}")

    def check(self) -> None:
        """At least one field must be coupled: a plugin loaded to send to EBFM
        and coupled to nothing is an unfinished configuration. Whether EBFM
        needs every field is EBFM's to check."""
        uncoupled = [name for name, field in self._fields.items()
                     if field.role != yac.ExchangeType.SOURCE]
        if len(uncoupled) == len(self._fields):
            raise self._error(
                f"no couple takes any field of {COMPONENT_NAME}; the plugin "
                f"offers {', '.join(FIELD_NAMES)}")
        if uncoupled:
            self._log(f"not coupled, nobody receives: {', '.join(uncoupled)}")
        self._coupled = {name: field for name, field in self._fields.items()
                         if name not in uncoupled}
        self._log(f"sending to EBFM: {', '.join(self._coupled)}")

    def send(self, when: datetime, forcing: AtmosphereForcing) -> bool:
        """Send ICON's state at `when`, the end of the time step just done.

        Raises `CouplingError` if YAC labels this exchange with another time:
        the lag of the couple then disagrees with ICON putting at the end of
        its step, and EBFM would get the state of a different time than it
        believes. Returns whether data left.
        """
        name, field = next(iter(self._coupled.items()))
        # read before the exchange it labels
        exchange_time = parse_datetime(field.datetime)
        if exchange_time != when:
            raise self._error(
                f"{name} is exchanged for {exchange_time.isoformat()} where "
                f"ICON is at {when.isoformat()}; the source lag of the couple "
                "must be 1, since the plugin puts at the end of ICON's step")
        sent = False
        for name, field in self._coupled.items():
            action = field.put(getattr(forcing, name))
            # YAC only warns about this, and the warning is easily missed in
            # the output of a coupled run.
            if action.out_of_bound:
                raise self._error(
                    f"field '{name}' was put past the end of the run; ICON "
                    "and the configured end date disagree")
            sent |= action in (yac.Action.COUPLING, yac.Action.PUT_FOR_RESTART)
        return sent
