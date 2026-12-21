# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Selects the plugin's coupler at run time.

The contract is `coupler_base.Coupler`; this module knows the implementations
by the name the plugin options select them with and creates the one a run asks
for. Only the module of that implementation is imported, so a run that does
not select YAC never loads it.
"""

from __future__ import annotations

import importlib

from ebfm_comin.coupling.coupler_base import Coupler, CouplingError

#: The implementations the plugin can be run with: name in the options,
#: module and class
IMPLEMENTATIONS = {
    "yac": ("ebfm_comin.coupling.coupler_yac", "CouplerYac"),
    "none": ("ebfm_comin.coupling.coupler_none", "CouplerNone"),
}

#: The implementation a run gets unless it asks for another
DEFAULT_NAME = "yac"


def create(coupler_name: str, comp_name: str, instance_id: int) -> Coupler:
    """Attach to the coupling library `coupler_name` names, for one component.

    `instance_id` identifies the library instance ICON initialised.
    """
    if coupler_name not in IMPLEMENTATIONS:
        raise CouplingError(
            f"[{comp_name}] no coupling library called '{coupler_name}' is "
            "available to this plugin")
    module_name, class_name = IMPLEMENTATIONS[coupler_name]
    implementation = getattr(importlib.import_module(module_name), class_name)
    return implementation(comp_name, instance_id)
