# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Checks that two ICON runs wrote bitwise identical NetCDF output.

    python test/icon/compare_output.py RUNDIR_A RUNDIR_B

Compares every `*.nc` file ICON wrote in RUNDIR_A (the links to input files
excluded) with the file of the same name in RUNDIR_B: the same variables, and
the same bytes in each. Exits non-zero on any difference.
"""

import sys
from pathlib import Path

import netCDF4
import numpy as np


def compare(path_a: Path, path_b: Path) -> list[str]:
    with netCDF4.Dataset(path_a) as a, netCDF4.Dataset(path_b) as b:
        if set(a.variables) != set(b.variables):
            return [f"variables differ: {set(a.variables) ^ set(b.variables)}"]
        return [name for name, variable in a.variables.items()
                if np.asarray(variable[:]).tobytes()
                != np.asarray(b.variables[name][:]).tobytes()]


def main() -> int:
    rundir_a, rundir_b = (Path(arg) for arg in sys.argv[1:3])
    outputs = sorted(path for path in rundir_a.glob("*.nc")
                     if not path.is_symlink())
    if not outputs:
        print(f"ERROR: no output in {rundir_a}", file=sys.stderr)
        return 1
    failed = False
    for path_a in outputs:
        path_b = rundir_b / path_a.name
        if not path_b.exists():
            print(f"{path_a.name}: missing in {rundir_b}")
            failed = True
            continue
        differ = compare(path_a, path_b)
        print(f"{path_a.name}: {'different: ' + ', '.join(differ) if differ else 'identical'}")
        failed |= bool(differ)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
