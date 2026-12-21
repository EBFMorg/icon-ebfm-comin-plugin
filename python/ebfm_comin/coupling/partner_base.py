# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""What a partner-specific coupling module is to the plugin.

A partner is an object with one method per stage of the definition phase.
`coupling.Coupling` calls each stage on every partner of the run, at the
ComIn entry point ICON calls for that stage. Adding a partner is adding a
class and an entry in `coupling.Partners`; no stage of the basic module has
to learn its name.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass
from datetime import timedelta

from ebfm_comin.coupling.coupler_base import Coupler


@dataclass(frozen=True)
class Setup:
    """What ICON describes about itself at setup, for every partner.

    A partner takes what it needs from it and ignores the rest.
    """

    #: Number of cells of this process, halo included
    num_cells: int
    #: ICON's time step, which is the time step of every field
    timestep: timedelta


class Partner(abc.ABC):
    """A coupling partner of the plugin. A partner holds the handles of the
    fields it defines."""

    def __init__(self, coupler: Coupler):
        self.coupler = coupler

    @abc.abstractmethod
    def define(self, setup: Setup) -> None:
        """Before ICON synchronises the definitions: the fields of this
        partner."""

    @abc.abstractmethod
    def check(self) -> None:
        """After ICON has ended the definition phase: checks that need the
        role of a field."""
