# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Stands in for EBFM in the tests: receives the forcing and checks it.

A YAC component `ebfm` on a small regular grid of its own. It reads the
coupling configuration, takes its time step from what the plugin declared and
receives every field for every exchange of the run.

With `--values fake` (the replay tests) each value must be the one
`fake_icon_fields.py` wrote: the interpolation is a nearest neighbour copy and
every ICON cell holds the same value, so the values must arrive exactly. With
`--values any` (a real ICON run) every value must be finite, and the range of
each field is reported.

Exits non-zero on any mismatch, and when the number of exchanges differs from
`--expect`.
"""

import argparse
import sys
from datetime import datetime

import numpy as np

import yac

from fake_values import FAKE_FORCING

COMP_NAME = "ebfm"
GRID_NAME = "ebfm_grid"
ICON_COMP_NAME = "ebfm_comin"
ICON_GRID_NAME = "icon_atmos_grid"


def iso(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=None)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", help="YAC coupling configuration")
    parser.add_argument("--expect", type=int, required=True,
                        help="number of exchanges the run must have")
    parser.add_argument("--values", choices=("fake", "any"), default="fake",
                        help="what the received values are checked against")
    parser.add_argument("--timestep",
                        help="ISO 8601 time step of the stand-in, which has to "
                             "be the coupling period (default: the time step "
                             "of the plugin's fields)")
    args = parser.parse_args()

    instance = yac.YAC()
    instance.read_config_yaml(args.config)
    comp = instance.def_comp(COMP_NAME)

    # 2 x 2 cells of 10 degrees, somewhere over Greenland
    lon = np.radians(np.array([-50.0, -40.0, -30.0]))
    lat = np.radians(np.array([60.0, 70.0, 80.0]))
    grid = yac.Reg2dGrid(GRID_NAME, lon, lat)
    points = grid.def_points(
        yac.Location.CELL, 0.5 * (lon[1:] + lon[:-1]),
        0.5 * (lat[1:] + lat[:-1]))

    instance.sync_def()
    timestep = args.timestep or instance.get_field_timestep(
        ICON_COMP_NAME, ICON_GRID_NAME, "tas")
    fields = {
        name: yac.Field.create(name, comp, points, 1, timestep,
                               yac.TimeUnit.ISO_FORMAT)
        for name in FAKE_FORCING}
    instance.enddef()

    for name, field in fields.items():
        if field.role != yac.ExchangeType.TARGET:
            print(f"ERROR: {name} is not coupled", file=sys.stderr)
            return 1

    end = iso(instance.end_datetime)
    first = fields["tas"]
    exchanges = 0
    while iso(first.datetime) <= end:
        when = first.datetime
        for name, field in fields.items():
            data, action = field.get()
            if action.update_only:
                print(f"ERROR: nothing received for {name} at {when}",
                      file=sys.stderr)
                return 1
            if args.values == "fake" and not np.all(data == FAKE_FORCING[name]):
                print(f"ERROR: {name} at {when}: received {np.unique(data)}, "
                      f"expected {FAKE_FORCING[name]}", file=sys.stderr)
                return 1
            if args.values == "any":
                if not np.all(np.isfinite(data)):
                    print(f"ERROR: {name} at {when}: non-finite values",
                          file=sys.stderr)
                    return 1
                print(f"{when}: {name:8s} {data.min():12.6g} .. "
                      f"{data.max():12.6g}")
        exchanges += 1
        print(f"{when}: all {len(fields)} fields as expected")

    print(f"received {exchanges} exchanges, run "
          f"{instance.start_datetime} to {instance.end_datetime}")
    instance.cleanup()
    if exchanges != args.expect:
        print(f"ERROR: expected {args.expect} exchanges", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
