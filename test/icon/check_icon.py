# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""ComIn plugin that checks, in a real ICON run, what the EBFM plugin relies on.

- It writes every variable ComIn exposes to `comin_variables.txt` and stops
  the run if one the EBFM plugin reads is missing.
- After ICON has synchronised the coupling definitions, it looks at them
  through a YAC handle of its own: it has to see the components of ICON
  (`atmo`), of the EBFM plugin (`ebfm_comin`) and of the partner (`ebfm`), and
  ICON's grid. Python bindings working on a YAC of their own would see none of
  these.

Its one option is the directory of the EBFM plugin's Python package. Test
only: it adds nothing to a run.
"""

import sys

import comin

sys.path.insert(0, comin.current_get_plugin_info().args[0])

import yac  # noqa: E402

from ebfm_comin.coupling.coupling import ICON_GRID_NAME  # noqa: E402
from ebfm_comin.icon import DOMAIN, ICON_VARIABLES  # noqa: E402

EXPECTED_COMPONENTS = ("atmo", "ebfm_comin", "ebfm")

rank = comin.parallel_get_host_mpi_rank()
instance_id = comin.descrdata_get_global().yac_instance_id


def report(message: str) -> None:
    if rank == 0:
        print(f"check_icon: {message}", flush=True)


report(f"YAC {yac.version()}, ICON's YAC instance id {instance_id}")
if instance_id < 0:
    raise RuntimeError("ICON has not initialised YAC")


@comin.EP_SECONDARY_CONSTRUCTOR
def list_variables():
    exposed = sorted(set(comin.var_list()))
    if rank == 0:
        with open("comin_variables.txt", "w") as listing:
            for name, domain in exposed:
                listing.write(f"{name} {domain}\n")
    report(f"{len(exposed)} variables exposed, listed in comin_variables.txt")
    missing = [name for name in ICON_VARIABLES.values()
               if (name, DOMAIN) not in exposed]
    if missing:
        raise RuntimeError(
            f"ComIn exposes none of {missing} in domain {DOMAIN}")
    report(f"all {len(ICON_VARIABLES)} variables the plugin reads exist")


@comin.EP_ATM_CPL_SYNCDEF_AFTER
def check_shared_instance():
    instance = yac.YAC.from_id(instance_id)
    components = instance.component_names
    missing = [name for name in EXPECTED_COMPONENTS if name not in components]
    if missing or ICON_GRID_NAME not in instance.grid_names:
        raise RuntimeError(
            f"YAC instance {instance_id} as the plugin sees it has components "
            f"{components} and grids {instance.grid_names}; expected "
            f"{EXPECTED_COMPONENTS} and {ICON_GRID_NAME}")
    report(f"shared YAC instance: components {components}, grid "
           f"{ICON_GRID_NAME} known")
