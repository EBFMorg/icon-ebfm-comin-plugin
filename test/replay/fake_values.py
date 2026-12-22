# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""The value every cell of each forcing field holds in the replay tests.

Keyed by the field names of the coupling. Each value is distinct, so a field
received under the wrong name is caught.
"""

FAKE_FORCING = {
    "tas": 263.15,
    "pr_snow": 2.0e-5,
    "pr": 3.0e-5,
    "sfcwind": 4.5,
    "rsds": 150.0,
    "rlds": 250.0,
    "clt": 0.6,
    "sfcpres": 98000.0,
    "huss": 2.5e-3,
}
