<!--
SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors

SPDX-License-Identifier: BSD-3-Clause
-->

# ICON EBFM ComIn Plugin

A ComIn plugin, in Python, that couples ICON to the firn model [EBFM](https://github.com/EBFMorg/EBFM) through YAC: it sends ICON's near-surface state to EBFM at the end of every ICON time step. The parts of the TerraDT coupling that a ComIn plugin cannot take over, and why, are listed in [`doc/comin_gaps.md`](doc/comin_gaps.md).

## Layout

- [`python/ebfm_comin_plugin.py`](python/ebfm_comin_plugin.py): the script ComIn's Python adapter runs.
- [`python/ebfm_comin/icon.py`](python/ebfm_comin/icon.py): the ComIn side, the only module that imports `comin`. It reads the AES fields `tas`, `prls`, `prlr`, `sfcwind`, `rsds`, `rlds`, `clt`, `pres_sfc` and `huss`.
- [`python/ebfm_comin/coupling/`](python/ebfm_comin/coupling): the coupling layer, built like the radiation component of YAC's `examples/coupling_layer`. `coupler_yac.py` is the only module that imports `yac`; `coupling_ebfm.py` is the only one that names EBFM's fields.
- [`test/`](test): unit tests of the coupling layer, and replay tests that run the plugin in ComIn's replay tool against a stand-in for EBFM.
- [`env/`](env): environment scripts and the build of the dependencies.

## Environment

ICON, the plugin, the replay tool and EBFM have to use one MPI and one YAC library. `env/build_dependencies.sh` builds yaxt, YAC (3.22 or newer, with its Python bindings), mpi4py and ComIn (1.0, with its Python adapter and replay tool) into a single prefix, which is also the Python venv the plugin runs in. The machine-specific paths are in one environment script per machine, [`env/local.sh`](env/local.sh) for a Linux machine with the system's OpenMPI; edit or override its variables for yours.

```sh
source env/local.sh
env/build_dependencies.sh
```

ICON is then built against the YAC, yaxt and ComIn of that prefix, so that it shares them with the plugin. This needs `config/generic/gcc.external-yac-cmake` in the ICON source tree, which the ICON branch `terradt-comin` has:

```sh
source env/local.sh
env/configure_icon.sh
make -C $ICON_BUILD_DIR -j 8
```

## Run Tests

The first run downloads ComIn's `test_nwp_R02B04` replay data from [gitlab.dkrz.de](https://gitlab.dkrz.de), so it needs network access. ComIn's installed CMake package is not usable (its targets are exported as `ComIn::ComIn::ComIn`), so the tests use ComIn's build tree, which has to be given as `-D`:

```sh
source env/local.sh
mkdir build && cd build && cmake .. -DComIn_DIR=$EBFM_COMIN_PREFIX/build/comin && ctest
```

| test | checks |
| --- | --- |
| `coupling_layer_unit_tests` | the coupling layer against a fake coupler, without MPI, YAC or ComIn |
| `ebfm_comin_coupled` | the plugin in the replay tool sends every field at every exchange; [`test/replay/ebfm_standin.py`](test/replay/ebfm_standin.py) receives the values [`test/replay/fake_icon_fields.py`](test/replay/fake_icon_fields.py) wrote |
| `ebfm_comin_uncoupled` | a run with nothing coupled to the plugin stops with a configuration error |
| `ebfm_comin_src_lag0` | a source lag other than 1 stops the run at the first exchange |

## Run Plugin with fake data and real EBFM

The real EBFM can take the place of `ebfm_standin.py` in the `ebfm_comin_coupled` replay test. It runs against the fake ICON data of `fake_icon_fields.py`, exchanges all 9 fields over 5 coupling steps, and uses the YAC of the environment above, so it is installed into the same venv:

```sh
source env/local.sh
pip install /path/to/your/EBFM/checkout
```

Run it from this repository's `build/ebfm_comin_coupled` test directory, with `EBFM_REPO_DIR` pointing at the EBFM checkout for its bundled example mesh:

```sh
cd build/ebfm_comin_coupled
rm -rf output out && mkdir output out
mpiexec -n 1 $EBFM_COMIN_PREFIX/bin/comin_replay ebfm_comin_coupled.nml \
      : -n 1 ebfm \
          --elmer-mesh "$EBFM_REPO_DIR/examples/elmer_wo_DEM/MESH" \
          --elmer-mesh-crs-epsg 3413 \
          --coupler-config ../../examples/coupling.yaml \
          --couple-to-icon-atmo \
          --no-shading \
          --start-time "2014-06-01T00:00:00" \
          --end-time "2014-06-01T00:25:00" \
          --time-step PT5M
```

* `--start-time` and `--end-time` must match the replay data
* `--time-step PT5M` must match ICON's time step in the replay data
* the directories `output` and `out` must exist

## Run the plugin in ICON

[`test/icon/run_ape.sh`](test/icon/run_ape.sh) runs ICON (built as in [Environment](#environment)) for 3 hours as an aquaplanet with AES physics, which needs no input data but a global R02B04 grid (`ICON_APE_GRID` in the environment script). With `--plugin yes` it loads the plugin and [`test/icon/check_icon.py`](test/icon/check_icon.py), and runs `ebfm_standin.py` as EBFM. With `--plugin no` it runs ICON alone in the same configuration. [`test/icon/compare_output.py`](test/icon/compare_output.py) then checks that the plugin leaves ICON's output bitwise unchanged:

```sh
source env/local.sh
test/icon/run_ape.sh --plugin yes
test/icon/run_ape.sh --plugin no
python test/icon/compare_output.py $ICON_BUILD_DIR/experiments/ebfm_comin_ape_yes $ICON_BUILD_DIR/experiments/ebfm_comin_ape_no
```

In the log of the run with the plugin (`run.log` in its run directory), `check_icon.py` reports that ComIn exposes all 9 variables the plugin reads (the full list is written to `comin_variables.txt`) and that its own YAC handle sees ICON's components, i.e. that the plugin works on ICON's YAC instance. The stand-in reports the range of every field it receives in each of the 3 hourly exchanges.

What ICON needs for the plugin, as `run_ape.sh` sets it up:

- some `coupled_to_*` switch in `coupling_mode_nml`, so that ICON initialises YAC; `coupled_to_output = .true.` needs no partner;
- a `coupling.yaml` that couples the plugin's component `ebfm_comin` on grid `icon_atmos_grid` to EBFM, with a source lag of 1;
- one `comin_plugin_nml` group with `plugin_library` set to ComIn's Python adapter (`libpython_adapter.so`) and `options` to the path of [`python/ebfm_comin_plugin.py`](python/ebfm_comin_plugin.py).

Known problem: with YAC 3.22 the run with the plugin completes, but an ICON process aborts afterwards, during ICON's clean-up of YAC, with a failed assertion in yaxt (`xt_mpi_comm_get_internal_attr`). Importing the `yac` Python module registers `yac_cfinalize` to run when the Python interpreter ends, and ComIn's Python adapter ends it before ICON cleans up YAC. The output of the run is complete.

### pre-commit

This project uses pre-commit hooks for some tasks described in detail below. To setup pre-commit please do the following:

```sh
pipx install pre-commit
pre-commit install
```

### Copyright and licensing

This project uses [REUSE](https://reuse.software/) to track information regarding copyright and licensing. Therefore, all files in this repository are required to provide the corresponding information. Please refer to the documentation of REUSE for details.

You can use pre-commit to automatically check if all files in the repository provide the necessary information:

```sh
pre-commit run reuse --all-files
```

If files are missing copyright information you can use the following command to annotate with reuse:

```sh
reuse annotate --license BSD-3-Clause --copyright "The ICON EBFM ComIn Plugin Authors" path/to/new/file
```
