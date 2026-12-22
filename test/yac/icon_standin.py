# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Stands in for ICON and ComIn in the tests against YAC.

It runs the plugin's coupling layer on a YAC instance of its own, in the order
ICON and its ComIn entry points do: YAC is initialised, the plugin registers
its component, ICON's component, the grid `icon_atmos_grid` with its points
`cell_centers` and the run period are defined, the plugin defines its fields,
ICON ends the definition phase, and the plugin checks its couples. Then it
sends `fake_values.FAKE_FORCING` at the end of every time step, as the plugin
does at `EP_ATM_INTEGRATE_AFTER`.

An error ends the run through YAC's abort, as ICON's `finish` does for the
plugin, so that the partner does not wait forever.
"""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

import yac

from ebfm_comin.coupling import (
    ICON_CELL_POINTS_NAME, ICON_GRID_NAME, AtmosphereForcing, Coupling)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "replay"))
from fake_values import FAKE_FORCING  # noqa: E402

#: The run of the replay data test_nwp_R02B04, so that the coupling
#: configurations of the replay tests apply unchanged
START = datetime(2014, 6, 1)
END = datetime(2014, 6, 1, 0, 25)
TIMESTEP = timedelta(minutes=5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", nargs="?",
                        help="YAC coupling configuration (none: no couples)")
    args = parser.parse_args()

    yac.def_calendar(yac.Calendar.PROLEPTIC_GREGORIAN)
    instance = yac.YAC()
    try:
        if args.config:
            instance.read_config_yaml(args.config)
        coupling = Coupling("ebfm_comin", instance.instance_id)
        instance.def_comp("atmo")

        # ICON's part: in a run, ICON defines its grid and cell points
        # (cpl_def_main), and the plugin looks them up by name. Here 4 x 3
        # cells of 10 degrees around Greenland.
        lon = np.radians(np.arange(-60.0, -19.0, 10.0))
        lat = np.radians(np.arange(55.0, 86.0, 10.0))
        grid = yac.Reg2dGrid(ICON_GRID_NAME, lon, lat)
        points = grid.def_points(
            yac.Location.CELL, 0.5 * (lon[1:] + lon[:-1]),
            0.5 * (lat[1:] + lat[:-1]), name=ICON_CELL_POINTS_NAME)
        instance.def_datetime(START.isoformat(), END.isoformat())

        coupling.define(num_cells=points.size, timestep=TIMESTEP)
        instance.sync_def()
        instance.enddef()
        coupling.check()

        forcing = AtmosphereForcing(**{
            name: np.full(points.size, value)
            for name, value in FAKE_FORCING.items()})
        when = START
        while when < END:
            when += TIMESTEP
            coupling.send(when, forcing)
    except Exception as error:
        yac.abort(error)
    instance.cleanup()
    return 0


if __name__ == "__main__":
    sys.exit(main())
