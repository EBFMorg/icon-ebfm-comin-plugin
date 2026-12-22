# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Tests of the plugin's coupling module that need no MPI run.

The coupling at run time is tested against YAC in `test_yac.py`.
"""

import pytest

pytest.importorskip("yac")

from ebfm_comin.coupling import (  # noqa: E402
    FIELD_CONVENTIONS, FIELD_NAMES, Coupling, CouplingError, parse_datetime)


def test_zone_designator_does_not_matter():
    assert (parse_datetime("2014-06-01T00:05:00.000")
            == parse_datetime("2014-06-01T00:05:00Z"))


def test_every_field_has_units_and_a_standard_name():
    assert set(FIELD_NAMES) == set(FIELD_CONVENTIONS)
    assert all(units and standard_name
               for units, standard_name in FIELD_CONVENTIONS.values())


def test_icon_without_yac_is_a_configuration_error():
    with pytest.raises(CouplingError, match="coupled_to_output"):
        Coupling("ebfm_comin", -1)
