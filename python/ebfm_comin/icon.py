# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""The ComIn side of the plugin: what it takes from ICON, and when.

The only module of the plugin that imports `comin`. It knows ICON's variables
and entry points and nothing about the coupling library; `coupling` knows the
coupling library and nothing about ComIn.

The forcing is read from the AES physics, as ICON's own EBFM coupling on the
`terradt` branch did. ICON puts at the end of every step, at
`EP_ATM_INTEGRATE_AFTER`, where ComIn's clock already shows the end of the
step.
"""

from __future__ import annotations

import argparse
from datetime import timedelta

import numpy as np

import comin

from ebfm_comin.coupling import (
    AtmosphereForcing, Coupling, Setup, parse_datetime)
from ebfm_comin.coupling import coupler

#: The ICON domain the plugin couples
DOMAIN = 1

#: The ICON variable (as ComIn names it) behind every field of
#: `AtmosphereForcing`. The AES physics registers `ssfl` as `prls`, `rsfl` as
#: `prlr` and `aclcov` as `clt` (`mo_aes_phy_memory.f90`).
ICON_VARIABLES = {
    "tas": "tas",
    "pr_snow": "prls",
    "pr": "prlr",
    "sfcwind": "sfcwind",
    "rsds": "rsds",
    "rlds": "rlds",
    "clt": "clt",
    "sfcpres": "pres_sfc",
    "huss": "huss",
}


def _parse_options(args: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ebfm_comin",
        description="ComIn plugin that couples ICON to EBFM")
    parser.add_argument(
        "--coupler", choices=sorted(coupler.IMPLEMENTATIONS),
        default=coupler.DEFAULT_NAME, help="coupling library")
    parser.add_argument(
        "--component-name", default="ebfm_comin",
        help="name of the plugin's component in the coupling configuration")
    return parser.parse_args(args)


def _cells(variable: comin.variable, num_cells: int) -> np.ndarray:
    """A 2D ICON variable as one value per cell of this process, in ICON's
    order of cells (index within a block first)."""
    return np.ravel(variable.to_3d, order="F")[:num_cells].copy()


class Plugin:
    """The plugin, created once when ICON loads it."""

    def __init__(self, args: list[str]):
        options = _parse_options(args)
        instance_id = comin.descrdata_get_global().yac_instance_id
        # Now, before ICON defines its components and so ends the
        # registration of components.
        self._coupling = Coupling(
            options.coupler, options.component_name, instance_id)
        self._variables: dict[str, comin.variable] = {}
        self._num_cells = 0

        comin.EP_SECONDARY_CONSTRUCTOR(self._request_variables)
        comin.EP_ATM_CPL_DEFCOMP_AFTER(self._define)
        comin.EP_ATM_CPL_ENDDEF_AFTER(self._check)
        comin.EP_ATM_INTEGRATE_AFTER(self._send)

    def _request_variables(self) -> None:
        self._variables = {
            field: comin.var_get(
                [comin.EP_ATM_INTEGRATE_AFTER], (name, DOMAIN),
                comin.COMIN_FLAG_READ)
            for field, name in ICON_VARIABLES.items()}

    def _define(self) -> None:
        self._num_cells = comin.descrdata_get_domain(DOMAIN).cells.ncells
        self._coupling.define(Setup(
            num_cells=self._num_cells,
            timestep=timedelta(
                seconds=comin.descrdata_get_timesteplength(DOMAIN))))

    def _check(self) -> None:
        self._coupling.check()

    def _send(self) -> None:
        forcing = AtmosphereForcing(**{
            field: _cells(variable, self._num_cells)
            for field, variable in self._variables.items()})
        self._coupling.partners.ebfm.send(
            parse_datetime(comin.current_get_datetime()), forcing)
