# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Tests of the coupling layer against a fake coupler: no MPI, YAC or ComIn.

Run from the repository root:

    python -m unittest discover -s test/python
"""

from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))

from ebfm_comin.coupling import (  # noqa: E402
    AtmosphereForcing, Coupling, CouplingError, Setup, coupler,
    parse_datetime)
from ebfm_comin.coupling.coupler_base import Coupler  # noqa: E402
from ebfm_comin.coupling.coupling_ebfm import FIELD_NAMES  # noqa: E402

START = datetime(2014, 6, 1)
STEP = timedelta(minutes=5)
NUM_CELLS = 4


class FakeField:
    def __init__(self, name, timestep):
        self.name = name
        self.timestep = timestep
        self.source = False
        # a source lag of 1: the first exchange belongs to the end of the
        # first step
        self.clock = START + timestep
        self.puts = []


class FakeCoupler(Coupler):
    """Records what the layer asks of the coupling library."""

    instances: list[FakeCoupler] = []

    def __init__(self, comp_name, instance_id):
        super().__init__(comp_name)
        self.predefined = False
        self.domain = None
        self.fields = {}
        FakeCoupler.instances.append(self)

    def predef_comp(self):
        self.predefined = True

    @property
    def rank(self):
        return 0

    def def_domain(self, grid_name, points_name, num_cells):
        self.domain = (grid_name, points_name, num_cells)

    def def_field(self, field_name, collection_size, timestep, metadata):
        field = FakeField(field_name, timestep)
        field.metadata = metadata
        self.fields[field_name] = field
        return field

    def field_name(self, field):
        return field.name

    def is_source(self, field):
        return field.source

    def is_target(self, field):
        return False

    def field_datetime(self, field):
        return field.clock

    def put(self, field, values):
        field.puts.append(np.array(values))
        field.clock += field.timestep
        return True

    def get(self, field, values):
        return False


def forcing(value: float) -> AtmosphereForcing:
    """A forcing whose field number i holds `value + i` everywhere."""
    return AtmosphereForcing(**{
        name: np.full(NUM_CELLS, value + i)
        for i, name in enumerate(FIELD_NAMES)})


class CouplingTest(unittest.TestCase):

    def setUp(self):
        coupler.IMPLEMENTATIONS["fake"] = (__name__, "FakeCoupler")
        FakeCoupler.instances.clear()
        self.coupling = Coupling("fake", "ebfm_comin", 0)
        self.cpl = FakeCoupler.instances[-1]
        self.coupling.define(Setup(num_cells=NUM_CELLS, timestep=STEP))

    def tearDown(self):
        del coupler.IMPLEMENTATIONS["fake"]

    def couple(self, *names):
        for name in names:
            self.cpl.fields[name].source = True
        self.coupling.check()

    def test_component_registered_when_created(self):
        self.assertTrue(self.cpl.predefined)

    def test_fields_live_on_icon_cell_centres(self):
        self.assertEqual(
            self.cpl.domain, ("icon_atmos_grid", "cell_centers", NUM_CELLS))

    def test_every_field_defined_with_units(self):
        self.assertEqual(set(self.cpl.fields), set(FIELD_NAMES))
        self.assertIn("units: K\n", self.cpl.fields["tas"].metadata)
        for field in self.cpl.fields.values():
            self.assertEqual(field.timestep, STEP)

    def test_sends_every_coupled_field_every_step(self):
        self.couple(*FIELD_NAMES)
        ebfm = self.coupling.partners.ebfm
        for step in (1, 2, 3):
            self.assertTrue(ebfm.send(START + step * STEP, forcing(step)))
        for i, name in enumerate(FIELD_NAMES):
            puts = self.cpl.fields[name].puts
            self.assertEqual(len(puts), 3)
            np.testing.assert_array_equal(puts[2], np.full(NUM_CELLS, 3 + i))

    def test_uncoupled_field_is_not_put(self):
        self.couple("tas", "pr")
        self.coupling.partners.ebfm.send(START + STEP, forcing(0))
        self.assertEqual(len(self.cpl.fields["tas"].puts), 1)
        self.assertEqual(self.cpl.fields["huss"].puts, [])

    def test_nothing_coupled_is_a_configuration_error(self):
        with self.assertRaisesRegex(CouplingError, "no couple takes any field"):
            self.coupling.check()

    def test_exchange_for_another_time_is_an_error(self):
        # what a source lag of 0 looks like from ICON's side
        self.couple(*FIELD_NAMES)
        with self.assertRaisesRegex(CouplingError, "source lag"):
            self.coupling.partners.ebfm.send(START, forcing(0))


class CouplerSelectionTest(unittest.TestCase):

    def test_none_is_refused(self):
        with self.assertRaisesRegex(CouplingError, "no coupling library"):
            coupler.create("none", "ebfm_comin", 0)

    def test_unknown_coupler_is_refused(self):
        with self.assertRaisesRegex(CouplingError, "no coupling library called"):
            coupler.create("oasis", "ebfm_comin", 0)


class DatetimeTest(unittest.TestCase):

    def test_zone_designator_does_not_matter(self):
        self.assertEqual(parse_datetime("2014-06-01T00:05:00.000"),
                         parse_datetime("2014-06-01T00:05:00Z"))


if __name__ == "__main__":
    unittest.main()
