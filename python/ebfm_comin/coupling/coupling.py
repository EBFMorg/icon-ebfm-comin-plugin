# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""The plugin's basic coupling module.

`Coupling` is the coupling layer as the ComIn side of the plugin sees it. It
holds no field name; the fields are in the partners.

ICON runs the definition phase of the coupling library, so the stages of the
layer are not called in one go but one per ComIn entry point:

| stage             | entry point                            |
| ----------------- | -------------------------------------- |
| `Coupling(...)`   | plugin load, before ICON's components  |
| `Coupling.define` | `EP_ATM_CPL_DEFCOMP_AFTER`             |
| `Coupling.check`  | `EP_ATM_CPL_ENDDEF_AFTER`              |

The component is registered when the plugin is loaded because ICON's own
component definition ends the registration of components.
"""

from __future__ import annotations

from typing import NamedTuple

from ebfm_comin.coupling import coupler
from ebfm_comin.coupling.coupling_ebfm import Ebfm
from ebfm_comin.coupling.partner_base import Partner, Setup

#: ICON's grid and the points on it the plugin's fields live on
#: (`mo_coupling_utils.f90`)
ICON_GRID_NAME = "icon_atmos_grid"
ICON_CELL_POINTS_NAME = "cell_centers"


class Partners(NamedTuple):
    """The partners of this run."""

    ebfm: Ebfm

    def present(self) -> list[Partner]:
        """Every partner the run has."""
        return [partner for partner in self if partner is not None]


class Coupling:
    """The coupling of the plugin, for the duration of an ICON run."""

    def __init__(self, coupler_name: str, comp_name: str, instance_id: int):
        """Register the plugin's component with the coupling library ICON
        initialised (`instance_id`); `coupler_name` selects the library, see
        `coupler`."""
        self._coupler = coupler.create(coupler_name, comp_name, instance_id)
        self._coupler.predef_comp()
        self._partners = Partners(ebfm=Ebfm(self._coupler))

    @property
    def partners(self) -> Partners:
        """The partners, through which the plugin sends. Their fields exist
        after `define`."""
        return self._partners

    def define(self, setup: Setup) -> None:
        """Take ICON's cell points, then let every partner define its fields.
        """
        cpl = self._coupler
        cpl.def_domain(ICON_GRID_NAME, ICON_CELL_POINTS_NAME, setup.num_cells)
        for partner in self._partners.present():
            partner.define(setup)
        cpl.log(f"fields defined on {ICON_GRID_NAME}/{ICON_CELL_POINTS_NAME}, "
                f"time step {setup.timestep}")

    def check(self) -> None:
        """After ICON has ended the definition phase: let every partner check
        how its fields are coupled."""
        for partner in self._partners.present():
            partner.check()
