# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""The plugin's coupler for a run with no coupling library.

Selected by `--coupler none`. The plugin does nothing but couple, so it has
no run without a coupling library, and creating this coupler is refused.
Every abstract method is still implemented, refusing too: Python creates no
instance of a class that leaves one out, so the contract holds for this
implementation as for any other.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import NoReturn

import numpy as np

from ebfm_comin.coupling.coupler_base import Coupler, CouplingError, Field


class CouplerNone(Coupler):
    """`Coupler` with no library behind it: every call is refused."""

    def __init__(self, comp_name: str, instance_id: int):
        super().__init__(comp_name)
        self._refuse("the coupler")

    def _refuse(self, operation: str) -> NoReturn:
        raise CouplingError(
            f"[{self.comp_name}] {operation} was asked for, but this run has "
            "no coupling library; the plugin cannot run without one")

    def predef_comp(self) -> None:
        self._refuse("predef_comp")

    @property
    def rank(self) -> int:
        self._refuse("rank")

    def def_domain(self, grid_name: str, points_name: str,
                   num_cells: int) -> None:
        self._refuse("def_domain")

    def def_field(self, field_name: str, collection_size: int,
                  timestep: timedelta, metadata: str) -> Field:
        self._refuse("def_field")

    def field_name(self, field: Field) -> str:
        self._refuse("field_name")

    def is_source(self, field: Field) -> bool:
        self._refuse("is_source")

    def is_target(self, field: Field) -> bool:
        self._refuse("is_target")

    def field_datetime(self, field: Field) -> datetime:
        self._refuse("field_datetime")

    def put(self, field: Field, values: np.ndarray) -> bool:
        self._refuse("put")

    def get(self, field: Field, values: np.ndarray) -> bool:
        self._refuse("get")
