# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""The contract every coupler of the plugin fulfils.

`Coupler` wraps a coupling library as the plugin uses it, stated once as an
abstract base class: Python refuses to create an implementation that lacks a
method. The implementations are `coupler_yac.CouplerYac` and
`coupler_none.CouplerNone`; `coupler.create` picks one at run time.

The plugin lives inside ICON, and ICON owns the coupling library: it
initialises it, defines its components, ends the definition phase and shuts it
down. A coupler therefore only adds to what ICON set up, at the entry points
ICON calls, and has no initialise, end-of-definition or finalise of its own.
It has no abort either: an exception leaving a ComIn callback ends every
process of the run through ICON's own abort.

Field handles are opaque: whatever `def_field` returns, the caller keeps and
passes back, and never looks into.
"""

from __future__ import annotations

import abc
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

_logger = logging.getLogger(__name__)

#: A field handle, as `Coupler.def_field` returns it
Field = Any


def parse_datetime(text: str) -> datetime:
    """An ISO 8601 date and time as a naive `datetime` in UTC.

    ICON and the coupling library both write UTC, one with and one without a
    zone designator; without this they would not compare equal.
    """
    value = datetime.fromisoformat(text)
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


class CouplingError(Exception):
    """The coupled system cannot run as configured.

    Raised, never caught by the layer. Leaving a ComIn callback, it ends the
    run.
    """


class Coupler(abc.ABC):
    """A coupling library, as the plugin uses it inside ICON."""

    def __init__(self, comp_name: str):
        self.comp_name = comp_name

    @abc.abstractmethod
    def predef_comp(self) -> None:
        """Register the plugin's component. Before ICON defines its own
        components, which also defines this one."""

    @property
    @abc.abstractmethod
    def rank(self) -> int:
        """Position of this process within the component. After ICON has
        defined its components."""

    @abc.abstractmethod
    def def_domain(self, grid_name: str, points_name: str,
                   num_cells: int) -> None:
        """Take the cell points every field of the plugin lives on from a
        grid ICON defined.

        `num_cells` is the number of cells of this process, halo included; a
        point set of another size is a `CouplingError`.
        """

    @abc.abstractmethod
    def def_field(self, field_name: str, collection_size: int,
                  timestep: timedelta, metadata: str) -> Field:
        """Declare one field of the plugin's component, with its conventions
        as metadata. `timestep` is how often the plugin puts or gets it."""

    @abc.abstractmethod
    def field_name(self, field: Field) -> str:
        """The name a field was defined with."""

    @abc.abstractmethod
    def is_source(self, field: Field) -> bool:
        """Whether some couple takes this field. After the definition phase.
        """

    @abc.abstractmethod
    def is_target(self, field: Field) -> bool:
        """Whether some couple provides this field. After the definition
        phase."""

    @abc.abstractmethod
    def field_datetime(self, field: Field) -> datetime:
        """The time the next exchange of this field belongs to.

        Read before the exchange it labels: every exchange advances the clock
        of the field.
        """

    @abc.abstractmethod
    def put(self, field: Field, values: np.ndarray) -> bool:
        """Offer one field, shaped `(levels, cells)` or `(cells,)`. Returns
        whether data left. A put past the end of the run raises
        `CouplingError`."""

    @abc.abstractmethod
    def get(self, field: Field, values: np.ndarray) -> bool:
        """Accept one field into `values`, shaped `(levels, cells)` or
        `(cells,)`. Returns whether new data arrived; `values` is untouched
        where nothing did."""

    # Written against the abstract methods above, so every implementation has
    # them without providing them.

    def error(self, message: str) -> CouplingError:
        """A configuration error of this component, ready to be raised."""
        return CouplingError(f"[{self.comp_name}] configuration: {message}")

    def log(self, message: str) -> None:
        """Report something, once for the component rather than per process.
        """
        if self.rank == 0:
            _logger.info("[%s] %s", self.comp_name, message)
