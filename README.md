<!--
SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors

SPDX-License-Identifier: BSD-3-Clause
-->

# ICON EBFM ComIn Plugin

A ComIn plugin, in Python, that couples ICON to the firn model [EBFM](https://github.com/EBFMorg/EBFM) through YAC: it sends ICON's near-surface state to EBFM at the end of every ICON time step.

## Layout

- [`python/ebfm_comin_plugin.py`](python/ebfm_comin_plugin.py): the script ComIn's Python adapter runs.
- [`python/ebfm_comin/icon.py`](python/ebfm_comin/icon.py): the ComIn side, the only module that imports `comin`. It reads the AES fields `tas`, `prls`, `prlr`, `sfcwind`, `rsds`, `rlds`, `clt`, `pres_sfc` and `huss`.
- [`python/ebfm_comin/coupling.py`](python/ebfm_comin/coupling.py): the side towards YAC, which sits between the plugin and EBFM. The only module that imports `yac`, and the only one that names EBFM's fields.
- [`test/`](test): tests of the plugin's coupling against YAC and against the real EBFM, and replay tests that run the plugin in ComIn's replay tool.
- [`env/`](env): the build of the dependencies of the replay tests and of ICON.

## Run Tests

The tests run with [tox](https://tox.wiki). [`test/yac/icon_standin.py`](test/yac/icon_standin.py) runs the plugin's coupling as ICON and ComIn would, and [`test/replay/ebfm_standin.py`](test/replay/ebfm_standin.py) receives as EBFM and checks every value it gets.

| tox environment | runs | needs |
| --- | --- | --- |
| `py311` ... `py314` | the plugin's coupling against YAC, without ICON and ComIn: every field arrives unchanged, nothing coupled and a source lag other than 1 are errors | Open MPI (`mpiexec`, `libmpi`); the `yac` package comes from PyPI |
| `ebfm` | the plugin's coupling against the real EBFM (from PyPI, with its Greenland example mesh) for 5 coupling steps | the same, and network access for the mesh |
| `replay` | the plugin itself in ComIn's replay tool, with the cases of `py3xx` | the environment below |

```sh
tox -e py312
tox -e ebfm
```

CI runs `py311` to `py314` and `ebfm`.

## Replay tests

The replay tests run the plugin in ComIn's replay tool, with [`test/replay/fake_icon_fields.py`](test/replay/fake_icon_fields.py) providing the ICON fields and `ebfm_standin.py` as EBFM. ICON, the plugin, the replay tool and EBFM have to use one MPI and one YAC library. `env/build_dependencies.sh` builds yaxt, YAC (3.22 or newer, with its Python bindings), mpi4py and ComIn (1.0, with its Python adapter and replay tool) into a single prefix, which is also the Python venv the plugin runs in. The machine-specific settings go into an environment script for your machine, which sets the prefix (`EBFM_COMIN_PREFIX`), the source directories (`YAXT_SRC_DIR`, `YAC_SRC_DIR`, `COMIN_SRC_DIR`), the MPI compiler wrappers (`CC`, `CXX`, `FC`) and a Python with a shared libpython (`PYTHON_BASE`), and activates the venv once it exists:

```sh
source path/to/your_env.sh
env/build_dependencies.sh
tox -e replay
```

[`test/python/test_replay.py`](test/python/test_replay.py) runs ComIn's replay tool from `EBFM_COMIN_PREFIX` on ComIn's recording `test_nwp_R02B04` of an NWP run. The first run downloads the recording from [gitlab.dkrz.de](https://gitlab.dkrz.de) into pytest's cache, so it needs network access. The tests check that the plugin sends every field at every exchange and the stand-in receives the values `fake_icon_fields.py` wrote, that a run with nothing coupled to the plugin stops with a configuration error, and that a source lag other than 1 stops the run at the first exchange.

## Run Plugin with fake data and real EBFM

The real EBFM (0.10.0 or newer) can take the place of `ebfm_standin.py` in the coupled replay test. It runs against the fake ICON data of `fake_icon_fields.py`, exchanges all 9 fields over 5 coupling steps, and uses the YAC of the environment above, so it is installed into the same venv:

```sh
source path/to/your_env.sh
pip install /path/to/your/EBFM/checkout
```

Let the coupled replay test write its run directory, with the namelist of the replay tool, to a fixed place:

```sh
mkdir -p build
tox -e replay -- -k every_field --basetemp=$PWD/build/replay
```

Run EBFM from that directory, with `EBFM_REPO_DIR` pointing at the EBFM checkout for its bundled example mesh and `EBFM_COMIN_REPO_DIR` at this repository:

```sh
cd $EBFM_COMIN_REPO_DIR/build/replay/test_every_field_*current
rm -rf output out && mkdir output out
mpiexec -n 1 $EBFM_COMIN_PREFIX/bin/comin_replay replay.nml \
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
- one `comin_plugin_nml` group with `plugin_library` set to ComIn's Python adapter (`libpython_adapter.so`) and `options` to the path of [`python/ebfm_comin_plugin.py`](python/ebfm_comin_plugin.py);
- EBFM 0.10.0 or newer on the other side of the coupling.

Known problem: until a YAC release contains YAC merge request [!781](https://gitlab.dkrz.de/YAC/YAC-dev/-/merge_requests/781) (YAC 3.22 and 3.23 do not), every ICON run with the plugin aborts in ICON's clean-up of YAC, right after the last time step and the plugin's last put. An ICON process ends with SIGABRT (signal 6), and the log shows this yaxt assertion:

```
xt_mpi_comm_get_internal_attr: Assertion `xt_mpi_comm_internal_keyval != MPI_KEYVAL_INVALID' failed.
```

ICON's own output is complete. `mpiexec` then ends the whole MPMD job, EBFM included, and exits with code 134. EBFM's last time step needs that last put, so EBFM does not finish it: it writes no restart file and never closes its output, and all of EBFM's output is lost. A coupled run with EBFM therefore needs YAC with !781: a YAC release that contains it or, until then, the YAC-dev branch [`py-exit-hook-embedded-host`](https://gitlab.dkrz.de/YAC/YAC-dev/-/tree/py-exit-hook-embedded-host) of [!781](https://gitlab.dkrz.de/YAC/YAC-dev/-/merge_requests/781). The cause: importing the `yac` Python module registers `yac_cfinalize` to run when the Python interpreter ends, and ComIn's Python adapter ends it before ICON cleans up YAC.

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
