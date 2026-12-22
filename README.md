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
- [`test/`](test): unit tests of the coupling layer, tests against YAC, and replay tests that run the plugin in ComIn's replay tool, each against a stand-in for EBFM.
- [`env/`](env): the build of the dependencies of the replay tests and of ICON.

## Run Tests

The tests run with [tox](https://tox.wiki):

| tox environment | runs | needs |
| --- | --- | --- |
| `unit` | the unit tests of the coupling layer, against a fake coupler | Python only |
| `yac` | the coupling layer against YAC, without ICON and ComIn: [`test/yac/icon_standin.py`](test/yac/icon_standin.py) runs it as ICON and ComIn would, [`test/replay/ebfm_standin.py`](test/replay/ebfm_standin.py) receives as EBFM. Checks that every field arrives unchanged, that nothing coupled and a source lag other than 1 are errors | Open MPI (`mpiexec`, `libmpi`); the `yac` package comes from PyPI |
| `replay` | the same cases with the plugin itself, in ComIn's replay tool | the environment below |

```sh
tox -e unit
tox -e yac
```

CI runs `unit` and `yac`.

## Replay tests

The replay tests run the plugin in ComIn's replay tool, with [`test/replay/fake_icon_fields.py`](test/replay/fake_icon_fields.py) providing the ICON fields and `ebfm_standin.py` as EBFM. ICON, the plugin, the replay tool and EBFM have to use one MPI and one YAC library. `env/build_dependencies.sh` builds yaxt, YAC (3.22 or newer, with its Python bindings), mpi4py and ComIn (1.0, with its Python adapter and replay tool) into a single prefix, which is also the Python venv the plugin runs in. The machine-specific settings go into an environment script for your machine, which sets the prefix (`EBFM_COMIN_PREFIX`), the source directories (`YAXT_SRC_DIR`, `YAC_SRC_DIR`, `COMIN_SRC_DIR`), the MPI compiler wrappers (`CC`, `CXX`, `FC`) and a Python with a shared libpython (`PYTHON_BASE`), and activates the venv once it exists:

```sh
source path/to/your_env.sh
env/build_dependencies.sh
tox -e replay
```

`tox -e replay` sets up the replay tests with ComIn's CMake functions and runs them with `ctest`. The first run downloads ComIn's `test_nwp_R02B04` replay data from [gitlab.dkrz.de](https://gitlab.dkrz.de), so it needs network access. ComIn's installed CMake package is not usable (its targets are exported as `ComIn::ComIn::ComIn`), so the tests use ComIn's build tree.

| replay test | checks |
| --- | --- |
| `ebfm_comin_coupled` | the plugin sends every field at every exchange, and the stand-in receives the values `fake_icon_fields.py` wrote |
| `ebfm_comin_uncoupled` | a run with nothing coupled to the plugin stops with a configuration error |
| `ebfm_comin_src_lag0` | a source lag other than 1 stops the run at the first exchange |

## Run Plugin with fake data and real EBFM

The real EBFM can take the place of `ebfm_standin.py` in the `ebfm_comin_coupled` replay test. It runs against the fake ICON data of `fake_icon_fields.py`, exchanges all 9 fields over 5 coupling steps, and uses the YAC of the environment above, so it is installed into the same venv:

```sh
source path/to/your_env.sh
pip install /path/to/your/EBFM/checkout
```

Run it from the directory of the `ebfm_comin_coupled` test, which `tox -e replay` sets up, with `EBFM_REPO_DIR` pointing at the EBFM checkout for its bundled example mesh and `EBFM_COMIN_REPO_DIR` at this repository:

```sh
cd $EBFM_COMIN_REPO_DIR/.tox/replay/tmp/build/ebfm_comin_coupled
rm -rf output out && mkdir output out
mpiexec -n 1 $EBFM_COMIN_PREFIX/bin/comin_replay ebfm_comin_coupled.nml \
      : -n 1 ebfm \
          --elmer-mesh "$EBFM_REPO_DIR/examples/elmer_wo_DEM/MESH" \
          --elmer-mesh-crs-epsg 3413 \
          --coupler-config "$EBFM_COMIN_REPO_DIR/examples/coupling.yaml" \
          --couple-to-icon-atmo \
          --no-shading \
          --start-time "2014-06-01T00:00:00" \
          --end-time "2014-06-01T00:25:00" \
          --time-step PT5M
```

* `--start-time` and `--end-time` must match the replay data
* `--time-step PT5M` must match ICON's time step in the replay data
* the directories `output` and `out` must exist

## Use the plugin in ICON

What ICON needs for the plugin:

- ICON built against the YAC, yaxt and ComIn of the prefix above, so that it shares them with the plugin (with `config/generic/gcc.external-yac-cmake` from ICON's `terradt` branch, `--with-external-yac --with-external-yaxt --enable-comin=external`);
- the AES physics, which provides the fields the plugin reads;
- some `coupled_to_*` switch in `coupling_mode_nml`, so that ICON initialises YAC; `coupled_to_output = .true.` needs no partner;
- a `coupling.yaml` that couples the plugin's component `ebfm_comin` on grid `icon_atmos_grid` to EBFM, with a source lag of 1;
- one `comin_plugin_nml` group with `plugin_library` set to ComIn's Python adapter (`libpython_adapter.so`) and `options` to the path of [`python/ebfm_comin_plugin.py`](python/ebfm_comin_plugin.py).

Known problem: with YAC 3.22 and 3.23 the run with the plugin completes, but an ICON process aborts afterwards, during ICON's clean-up of YAC, with a failed assertion in yaxt (`xt_mpi_comm_get_internal_attr`). Importing the `yac` Python module registers `yac_cfinalize` to run when the Python interpreter ends, and ComIn's Python adapter ends it before ICON cleans up YAC. The output of the run is complete.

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
