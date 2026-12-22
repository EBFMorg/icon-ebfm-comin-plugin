# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""ComIn plugin that provides the AES fields the EBFM plugin reads.

The replay data comes from an NWP run, which has none of them. This plugin
adds them and fills every cell with `fake_values.FAKE_FORCING` before each
time step. Test-only: never load it into a real ICON run.

Its one option is the directory of the plugin's Python package, which names
the fields.
"""

import sys

import numpy as np

import comin

sys.path.insert(0, comin.current_get_plugin_info().args[0])

from ebfm_comin.icon import DOMAIN, ICON_VARIABLES  # noqa: E402
from fake_values import FAKE_FORCING  # noqa: E402

for name in ICON_VARIABLES.values():
    comin.var_request_add((name, DOMAIN), False)
    comin.request_metadata((name, DOMAIN)).update(
        zaxis_id=comin.COMIN_ZAXIS_2D, restart=False, tracer=False)

variables = {}


@comin.EP_SECONDARY_CONSTRUCTOR
def request_access():
    for field, name in ICON_VARIABLES.items():
        variables[field] = comin.var_get(
            [comin.EP_ATM_INTEGRATE_BEFORE], (name, DOMAIN),
            comin.COMIN_FLAG_WRITE)


@comin.EP_ATM_INTEGRATE_BEFORE
def fill():
    for field, variable in variables.items():
        np.asarray(variable)[...] = FAKE_FORCING[field]
