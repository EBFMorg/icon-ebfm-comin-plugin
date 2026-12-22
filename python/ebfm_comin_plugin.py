# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""The script ComIn's Python adapter runs when ICON loads the plugin.

Give its path as the plugin's `options` in `comin_plugin_nml`. The adapter puts
this directory on `sys.path` only while the script runs, so everything is
imported here.
"""

import logging

from ebfm_comin.icon import Plugin

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

PLUGIN = Plugin()
