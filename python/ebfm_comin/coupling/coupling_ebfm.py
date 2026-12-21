# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Everything the plugin exchanges with EBFM.

The plugin's partner-specific coupling module for EBFM, and the only place in
the plugin where EBFM's fields are named. Its counterpart is EBFM's
`ebfm.coupling.components.icon_atmo`.

To the ComIn side of the plugin it is a way to send ICON's near-surface state
at the end of every ICON time step. The plugin puts every step; how often the
data crosses to EBFM, and how it is averaged on the way, is the coupling
configuration's business.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from datetime import datetime

import numpy as np

from ebfm_comin.coupling.partner_base import Partner, Setup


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


class Ebfm(Partner):
    """EBFM, as the plugin is coupled to it."""

    def define(self, setup: Setup) -> None:
        """One field per entry of `AtmosphereForcing`, put every ICON step.
        """
        self._fields = {
            name: self.coupler.def_field(
                name, 1, setup.timestep,
                f"units: {units}\nstandard_name: {standard_name}")
            for name, (units, standard_name) in FIELD_CONVENTIONS.items()}

    def check(self) -> None:
        """At least one field must be coupled: a plugin loaded to send to
        EBFM and coupled to nothing is an unfinished configuration. Whether
        EBFM needs every field is EBFM's to check."""
        coupler = self.coupler
        uncoupled = [name for name, field in self._fields.items()
                     if not coupler.is_source(field)]
        if len(uncoupled) == len(self._fields):
            raise coupler.error(
                f"no couple takes any field of {coupler.comp_name}; the "
                f"plugin offers {', '.join(FIELD_NAMES)}")
        if uncoupled:
            coupler.log(f"not coupled, nobody receives: {', '.join(uncoupled)}")
        self._coupled = {name: field for name, field in self._fields.items()
                         if name not in uncoupled}
        coupler.log(f"sending to EBFM: {', '.join(self._coupled)}")

    def send(self, when: datetime, forcing: AtmosphereForcing) -> bool:
        """Send ICON's state at `when`, the end of the time step just done.

        Raises `CouplingError` if the coupled system labels this exchange
        with another time: the lag of the couple then disagrees with ICON
        putting at the end of its step, and EBFM would get the state of a
        different time than it believes. Returns whether data left.
        """
        coupler = self.coupler
        name, field = next(iter(self._coupled.items()))
        # read before the exchange it labels
        exchange_time = coupler.field_datetime(field)
        if exchange_time != when:
            raise coupler.error(
                f"{name} is exchanged for {exchange_time.isoformat()} where "
                f"ICON is at {when.isoformat()}; the source lag of the couple "
                "must be 1, since the plugin puts at the end of ICON's step")
        sent = False
        for name, field in self._coupled.items():
            sent |= coupler.put(field, getattr(forcing, name))
        return sent
