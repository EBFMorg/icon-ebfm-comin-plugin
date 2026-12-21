# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""The YAC implementation of the plugin's coupler.

The only module of the plugin that imports `yac`. `coupler.create` imports it
when a run selects it, and only then.

It works on ICON's own YAC instance, so the `yac` Python bindings must resolve
to the same shared YAC library as ICON: one copy of YAC per process. It needs
YAC 3.22 or newer.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np

import yac

from ebfm_comin.coupling.coupler_base import (
    Coupler, CouplingError, Field, parse_datetime)


def _seconds(step: timedelta) -> str:
    """`step` in whole seconds, as the coupling library takes it."""
    seconds = step.total_seconds()
    if seconds <= 0 or seconds != int(seconds):
        raise ValueError(f"{step} is not a positive whole number of seconds")
    return str(int(seconds))


class CouplerYac(Coupler):
    """`Coupler` on YAC. Every method is documented in `Coupler`."""

    def __init__(self, comp_name: str, instance_id: int):
        """`instance_id` is the YAC instance ICON initialised, -1 if none."""
        super().__init__(comp_name)
        if instance_id < 0:
            raise CouplingError(
                f"[{comp_name}] ICON has not initialised YAC; set one of the "
                "coupled_to_* switches in coupling_mode_nml (coupled_to_output "
                "needs no partner)")
        self._instance = yac.YAC.from_id(instance_id)
        self._comp = None
        self._grid_name = None
        self._points = None

    def predef_comp(self) -> None:
        self._comp = self._instance.predef_comp(self.comp_name)

    @property
    def rank(self) -> int:
        return self._comp.rank

    def def_domain(self, grid_name: str, points_name: str,
                   num_cells: int) -> None:
        # YAC aborts itself if ICON defined no such grid or points. Its
        # list of grid names is no test for that: before the definitions are
        # synchronised it holds only the grids the configuration names.
        points = self._instance.get_grid(grid_name).get_points(
            yac.Location.CELL, points_name)
        if points.size != num_cells:
            raise self.error(
                f"{grid_name}/{points_name} has {points.size} points on this "
                f"process where ICON has {num_cells} cells")
        self._grid_name = grid_name
        self._points = points

    def def_field(self, field_name: str, collection_size: int,
                  timestep: timedelta, metadata: str) -> Field:
        field = yac.Field.create(
            field_name, self._comp, self._points, collection_size,
            _seconds(timestep), yac.TimeUnit.SECOND)
        # The bindings take the metadata as bytes and every name as str.
        self._instance.def_field_metadata(
            self.comp_name, self._grid_name, field_name, metadata.encode())
        return field

    def field_name(self, field: Field) -> str:
        return field.name

    def is_source(self, field: Field) -> bool:
        return field.role == yac.ExchangeType.SOURCE

    def is_target(self, field: Field) -> bool:
        return field.role == yac.ExchangeType.TARGET

    def field_datetime(self, field: Field) -> datetime:
        return parse_datetime(field.datetime)

    def put(self, field: Field, values: np.ndarray) -> bool:
        action = field.put(values)
        self._check_in_run(field, action)
        return action in (yac.Action.COUPLING, yac.Action.PUT_FOR_RESTART)

    def get(self, field: Field, values: np.ndarray) -> bool:
        _, action = field.get(values)
        self._check_in_run(field, action)
        return not action.update_only

    def _check_in_run(self, field: Field, action: yac.Action) -> None:
        # YAC only warns about this, and the warning is easily missed in the
        # output of a coupled run.
        if action.out_of_bound:
            raise self.error(
                f"field '{field.name}' was exchanged past the end of the run; "
                "ICON and the configured end date disagree")
