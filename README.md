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

The replay tests run the plugin in ComIn's replay tool, with [`test/replay/fake_icon_fields.py`](test/replay/fake_icon_fields.py) providing the ICON fields and `ebfm_standin.py` as EBFM. ICON, the plugin, the replay tool and EBFM have to use one MPI and one YAC library. `env/build_dependencies.sh` builds yaxt, YAC (3.22 or newer, with its Python bindings), mpi4py, ComIn (1.0, with its Python adapter and replay tool) and, for ICON, MTIME into a single prefix, which is also the Python venv the plugin runs in. The machine-specific settings go into an environment script for your machine, which sets the prefix (`EBFM_COMIN_PREFIX`), the source directories (`YAXT_SRC_DIR`, `YAC_SRC_DIR`, `COMIN_SRC_DIR`, `MTIME_SRC_DIR`), the MPI compiler wrappers (`CC`, `CXX`, `FC`) and a Python with a shared libpython (`PYTHON_BASE`), and activates the venv once it exists:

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

## Run the plugin in ICON

### Which ICON

- ICON's atmosphere alone (ICON-A, AES physics) coupled to EBFM: ICON `main`, unchanged. Tested with `f39fec3555`.
- ICON-A, ICON-Land and Elmer/Ice coupled to EBFM: ICON branch `terradt` (tested at `df411eeeb1`), which adds the coupling of EBFM to ICON-Land and of ICON-O to Elmer/Ice. `terradt` also has its own coupling of ICON-A to EBFM; keep it off (`coupled_to_ebfm = .false.` in `coupling_mode_nml`, the default) when the plugin runs.

### Build ICON

ICON has to use the YAC, yaxt and ComIn of a prefix built as for the [replay tests](#replay-tests), so that it shares them with the plugin, and EBFM is installed into the same prefix. A run with EBFM needs a YAC that contains YAC-dev merge request [!781](https://gitlab.dkrz.de/YAC/YAC-dev/-/merge_requests/781) (see "Known problem" below): until a YAC release does, build the prefix from the YAC-dev branch [`py-exit-hook-embedded-host`](https://gitlab.dkrz.de/YAC/YAC-dev/-/tree/py-exit-hook-embedded-host) (`YAC_SRC_DIR`, tested at `07ef2221c`) and yaxt 0.11.5.2 (`YAXT_SRC_DIR`, tag `v0.11.5.2`), the yaxt that YAC's CI uses for it.

With an external YAC, ICON's configure also requires an external MTIME: `env/build_dependencies.sh` builds the MTIME of ICON's `externals/mtime` (`MTIME_SRC_DIR` in the environment script) into the prefix as a static library, which ICON links into its executable as it would link its bundled copy; `env/build_dependencies.sh mtime` adds it to a prefix built without it. [`env/configure_icon.sh`](env/configure_icon.sh) configures ICON from `ICON_SRC_DIR` in `ICON_BUILD_DIR`, both set in the environment script, with ICON's `config/generic/gcc` and the flags of the prefix (`--with-external-yac --with-external-yaxt --with-external-mtime --enable-comin=external`). The steps are tested with ICON `main`:

```sh
source path/to/your_env.sh
env/build_dependencies.sh
pip install /path/to/your/EBFM/checkout
env/configure_icon.sh
make -C "$ICON_BUILD_DIR" -j 8
```

`ldd $ICON_BUILD_DIR/bin/icon` then lists `libyac_*`, `libyaxt_c` and `libcomin` from the prefix.

### Namelists

The plugin reads the AES physics fields (`iforcing = 2` in `run_nml`). ICON initialises YAC, and calls the plugin's coupling entry points, only if a `coupled_to_*` switch is on; `coupled_to_output` needs no partner. ComIn 1.0 reads one `comin_plugin_nml` group per plugin. In ICON's atmosphere namelist:

```
&coupling_mode_nml
 coupled_to_output = .true.
/
&comin_plugin_nml
 name           = 'ebfm_comin'
 plugin_library = '/path/to/prefix/lib/libpython_adapter.so'
 options        = '/path/to/icon-ebfm-comin-plugin/python/ebfm_comin_plugin.py'
/
```

`plugin_library` is ComIn's Python adapter in `EBFM_COMIN_PREFIX`, `options` the plugin's script in this repository.

### Coupling configuration

[`examples/coupling_icon.yaml`](examples/coupling_icon.yaml) couples the plugin's component `ebfm_comin` on ICON's grid `icon_atmos_grid` to EBFM. ICON reads it as `coupling.yaml` from its run directory, EBFM from `--coupler-config`. EBFM gets all 9 fields every 3 hours (`coupling_period: PT3H`, EBFM's default time step), as the average over ICON's time steps (`time_reduction: average`), interpolated first-order conservatively onto its mesh, with the nearest ICON cell for EBFM cells that ICON's cells do not cover completely. The source lag is 1, since the plugin puts at the end of an ICON time step. The coupling period has to be a multiple of ICON's time step and equal to EBFM's `--time-step`. The file sets no start and end date, ICON defines them; its calendar has to be ICON's.

### Start ICON and EBFM

EBFM (0.10.0 or newer) runs as further MPI processes of ICON's `mpiexec`. From an ICON run directory with the namelists above, for a run from 2020-01-01 to 2020-01-02 on EBFM's Greenland example mesh, with `EBFM_REPO_DIR` and `EBFM_COMIN_REPO_DIR` as above:

```sh
cd path/to/icon/run/directory
cp $EBFM_COMIN_REPO_DIR/examples/coupling_icon.yaml coupling.yaml
export OMP_NUM_THREADS=1
mpiexec -n 4 $ICON_BUILD_DIR/bin/icon \
      : -n 1 ebfm \
          --elmer-mesh "$EBFM_REPO_DIR/examples/greenland_mesh_v0/MESH" \
          --netcdf-dem-mesh-unstructured "$EBFM_REPO_DIR/examples/greenland_mesh_v0/xios_dem.nc" \
          --elmer-mesh-crs-epsg 3413 \
          --coupler-config coupling.yaml \
          --couple-to-icon-atmo \
          --no-shading \
          --start-time 2020-01-01T00:00:00Z \
          --end-time 2020-01-02T00:00:00Z \
          --time-step PT3H \
          --output-dir ebfm_output \
          --output-frequency PT3H \
          --restart-dir ebfm_restart
```

* `--start-time` and `--end-time` must match ICON's `experimentStartDate` and `experimentStopDate`
* `--time-step` must match the `coupling_period` of `coupling.yaml`
* with a YAC that contains !781, `mpiexec` exits with 0 after EBFM has written its last time step to `ebfm_output` and its restart file to `ebfm_restart`; with any other YAC, see "Known problem" below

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
