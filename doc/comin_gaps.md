<!--
SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors

SPDX-License-Identifier: BSD-3-Clause
-->

# What ComIn cannot do for the TerraDT coupling

The TerraDT coupling of ICON to EBFM and Elmer/Ice is implemented on the ICON
branch [`terradt`](https://gitlab.dkrz.de/icon/icon-mpim/-/tree/terradt) and on
the JSBACH branch `feature/ebfm-coupling`. This plugin moves the parts of it
that a ComIn plugin can do out of ICON. This file lists the parts it cannot do,
why, and what ComIn or ICON would have to offer instead. Until then those parts
stay as low-level code from `terradt`, and each is a candidate for ICON's (or
JSBACH's) own source.

That code is carried, without the parts this plugin provides, by the ICON
branch `terradt-comin`: ICON `main` plus the ICON-Land <-> EBFM hooks, the
ICON-O <-> Elmer/Ice coupling, and JSBACH branch `terradt-comin` (the `lice`
commits of `feature/ebfm-coupling` on JSBACH `main`).

References are to ICON `main` with ComIn 1.0 (`EP_ATM_CPL_*` names) unless they
name `terradt`.

## What a ComIn plugin can do

- Read and write any variable ComIn exposes, at the entry points the host
  calls. JSBACH variables are named `<process>_<variable>_<tile>`, e.g.
  `seb_t_lice` (`externals/jsbach/src/base/mo_jsb_memory_class.f90:162`).
- Request new variables of its own on ICON's grid
  (`comin_var_request_add`), with output and restart metadata.
- Register its own YAC component on ICON's YAC instance and borrow ICON's grid
  `icon_atmos_grid` and its points `cell_centers`.

It cannot add a term to an equation, a tile or process to JSBACH, or a branch
to a scheme. And it can only act where the host calls an entry point.

## Overview

| part of the coupling | on `terradt` | plugin? | blocked by |
|---|---|---|---|
| ICON-A -> EBFM forcing | `mo_atmo_ebfm_coupling.f90`, call in `mo_nh_stepping.f90` | **yes** | - |
| ICON-Land <-> EBFM exchange (YAC glue only) | `externals/jsbach/src/lice/mo_interface_lice_ebfm.f90` | possible, not done | depends on the `lice` physics below |
| `lice` tile, process and memory | JSBACH `src/lice/`, usecases | no | no JSBACH extension API |
| EBFM ground heat flux in the SEB, SSE off on `lice` | JSBACH `srf_energy_bal/mo_seb_land.f90` | partly | needs the `lice` tile; SSE cannot be switched off per tile |
| EBFM albedo in radiation | JSBACH `radiation/mo_rad_interface.f90` | no | no entry point inside JSBACH |
| firn water storage, EBFM runoff to HD | JSBACH `hydrology/` | no | no entry point inside JSBACH |
| ICON-O <-> Elmer/Ice | `mo_ocean_elmer_ice_coupling.f90`, ocean surface and sea ice | no | ComIn has no ocean entry points |
| switching YAC on | `coupled_to_ebfm`, `coupled_to_ebfm_land`, `coupled_to_elmer_ice` | workaround | no switch for "YAC for plugins only" |

## ICON-A -> EBFM: done by the plugin

`terradt` puts nine AES fields (`tas`, `ssfl`, `rsfl`, `sfcWind`, `rsds`,
`rlds`, `aclcov`, `pres_sfc`, `huss`) directly before `EP_ATM_INTEGRATE_AFTER`
(`terradt`: `src/atm_dyn_iconam/mo_nh_stepping.f90:1434-1450`). Nothing
changes them between that call and the entry point, so the plugin reads the
same values at `EP_ATM_INTEGRATE_AFTER`. It defines its fields at
`EP_ATM_CPL_DEFCOMP_AFTER` and checks their roles at `EP_ATM_CPL_ENDDEF_AFTER`.

Still to verify: on GPU, `terradt` copies the fields to the host before the
put. The plugin relies on ComIn for that.

## ICON-Land <-> EBFM: stays in JSBACH

`terradt` makes EBFM the firn model behind a dedicated land ice tile of
ICON-Land. JSBACH computes the surface energy balance of that tile every ICON
step, and EBFM provides the firn state it needs and takes the results
(JSBACH `docs/ebfm_icon_land_coupling.md`). Most of this is model physics, not
coupling.

### Exchange timing is not the obstacle

Under AES, ComIn 1.0 brackets the whole of JSBACH's step:

```
EP_ATM_PHYSICS_BEFORE                    mo_nh_stepping.f90:2477
  interface_iconam_aes
    jsbach_start_timestep                mo_interface_iconam_aes.f90:397   terradt gets from EBFM here
    aes_phy_main                         mo_interface_iconam_aes.f90:401
      EP_ATM_MICROPHYSICS_BEFORE/AFTER
      EP_ATM_RADIATION_BEFORE/AFTER
      EP_ATM_RADHEAT_BEFORE/AFTER
      TMX: JSBACH tasks (SEB, SSE, hydrology, radiation)   no entry point
    jsbach_finish_timestep               mo_interface_iconam_aes.f90:405   terradt puts to EBFM here
EP_ATM_PHYSICS_AFTER                     mo_nh_stepping.f90:2725
```

So a plugin could get at `EP_ATM_PHYSICS_BEFORE` and put at
`EP_ATM_PHYSICS_AFTER`. It would get before `jsbach_start_timestep` rather than
inside it; that this changes nothing is not verified.
`EP_ATM_SURFACE_*` and `EP_ATM_TURBULENCE_*` exist in ComIn 1.0, but only NWP
calls them.

### What blocks the rest

1. **The `lice` tile and process.** EBFM covers only Greenland, so `terradt`
   adds a second glacier tile `lice` next to `glac`, with its own process and
   memory (incl. restart and output): JSBACH `src/lice/`,
   `base/mo_jsb_model_usecases.f90`. ComIn has no way to add a tile or a
   process to JSBACH. The plugin can request variables of its own, but
   nothing in JSBACH reads them.
2. **The ground heat flux in the surface energy balance.** On `lice`, the SEB
   takes its ground heat flux and surface-layer heat capacity from EBFM's firn
   state, `ghf_cond * (t_sub - t_srf_old)` and `max(hcap_sub, hcap_min_lice)`
   (`terradt`: JSBACH `srf_energy_bal/mo_seb_land.f90:451`), and JSBACH's soil
   heat scheme (SSE) is not run on that tile
   (`base/mo_jsb_model_usecases.f90:219`). The term is explicit in the surface
   temperature, as the stock `grnd_hflx` is. The stock SEB reads `grnd_hflx`
   and `hcap_grnd` from the previous step (`mo_seb_land.f90:290`), so a plugin
   could write the same values into them before the SEB runs. What it cannot
   do is stop SSE on the tile, which overwrites both at the end of every step,
   and it needs a tile that covers only EBFM's ice (1). The stock SEB also adds
   residual phase-change energy (`le_pc_remain`) to `grnd_hflx`.
3. **The albedo.** JSBACH's radiation process uses EBFM's albedo on `lice`
   (JSBACH `radiation/mo_rad_interface.f90`). It is computed inside JSBACH's
   step, where no entry point is called.
4. **Water.** `terradt` adds a firn water storage `weq_firn` and a separate
   surface hydrology for `lice`, and routes EBFM's runoff to the HD model
   (JSBACH `hydrology/mo_hydro_interface.f90`, `mo_hydro_process.f90`). This
   too happens inside JSBACH's step.
5. **The initial surface temperature.** At experiment start, `terradt` sets
   the SEB temperatures of `lice` from the received `t_sub`. A plugin could do
   this at the first `EP_ATM_PHYSICS_BEFORE`, but only for variables that
   exist, i.e. only together with 1.

Once 1 to 5 exist in JSBACH, the YAC glue in `mo_interface_lice_ebfm.f90` and
the predefinition of the `icon-land` component (`terradt`: `cpl_predef_comp`
in `mo_coupling_utils.f90`, `jsb_construct_coupling`) could move into the
plugin, if ComIn exposes the `lice` variables for writing. Not verified.

## ICON-O <-> Elmer/Ice: stays in ICON-O

ComIn is an atmosphere interface: all its entry points are `EP_ATM_*` or
generic, and ICON-O calls none of them (`EP_ATM_OCEAN_*` belongs to the NWP
atmosphere). `terradt` also changes ocean physics, not only exchange:

- the ice-sheet freshwater fluxes enter the ocean surface volume and salt
  fluxes, and their heat content enters the surface heat budget
  (`terradt`: `src/ocean/boundary/mo_ocean_surface_refactor.f90`);
- four new ocean surface variables with restart
  (`FrshFlux_LiquidIceSheet`, `FrshFlux_SolidIceSheet`, `Temp_Oce_200_500`,
  `Sal_Oce_200_500`: `src/ocean/boundary/mo_ocean_surface_types.f90`,
  `src/ocean/boundary/mo_ocean_forcing.f90`).

## Switching YAC on

ICON initialises YAC, and calls `EP_ATM_CPL_*`, only if some `coupled_to_*`
flag in `coupling_mode_nml` is set. `terradt` adds `coupled_to_ebfm`,
`coupled_to_ebfm_land` and `coupled_to_elmer_ice`. The plugin needs none of
them, but needs some flag: `coupled_to_output = .true.` works without a
partner. A flag that asks for YAC on behalf of plugins would remove the
workaround.

## Not coupling

`terradt` also reads the surface elevation from `elevation` instead of
`oromea` (`src/shr_horizontal/mo_ext_data_init.f90:777`). This is unrelated to
ComIn.
