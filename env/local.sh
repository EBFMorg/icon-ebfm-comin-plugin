# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

# Build and run settings for a local Linux machine with the system's OpenMPI.
# Source it before building or running anything:
#
#   source env/local.sh
#
# Everything is built with one MPI and installed into one prefix, a Python
# venv: yaxt, YAC (with its Python bindings), mpi4py and ComIn. ICON, the
# plugin, the replay tool and EBFM then all load the same YAC.
#
# Every setting can be overridden from the environment.

# Install prefix of all dependencies, and the venv the plugin runs in
export EBFM_COMIN_PREFIX=${EBFM_COMIN_PREFIX:-${HOME}/Programming/icon-ebfm-venv}

# Source checkouts
export YAXT_SRC_DIR=${YAXT_SRC_DIR:-${HOME}/Programming/yaxt}
export YAC_SRC_DIR=${YAC_SRC_DIR:-${HOME}/Programming/YAC-dev}
export ICON_SRC_DIR=${ICON_SRC_DIR:-${HOME}/Programming/icon}
export COMIN_SRC_DIR=${COMIN_SRC_DIR:-${ICON_SRC_DIR}/externals/comin}

# ICON build directory, configured with the external YAC and ComIn above
export ICON_BUILD_DIR=${ICON_BUILD_DIR:-${ICON_SRC_DIR}/build-external}

# Global R02B04 ICON grid for the aquaplanet test runs (test/icon/run_ape.sh)
export ICON_APE_GRID=${ICON_APE_GRID:-${HOME}/Programming/TerraUbuntu/icon/build/experiments/esm_bb_ruby0/icon_grid_0013_R02B04_G.nc}

# Compilers: the MPI wrappers of the MPI the job launcher starts
export CC=${CC:-mpicc}
export CXX=${CXX:-mpicxx}
export FC=${FC:-mpif90}
export MPI_LAUNCH=${MPI_LAUNCH:-mpiexec}

# Python with a shared libpython, which ComIn's Python adapter embeds
export PYTHON_BASE=${PYTHON_BASE:-/usr/bin/python3}

export YAC_INSTALL_DIR=${EBFM_COMIN_PREFIX}
export PKG_CONFIG_PATH=${EBFM_COMIN_PREFIX}/lib/pkgconfig${PKG_CONFIG_PATH:+:${PKG_CONFIG_PATH}}
export CMAKE_PREFIX_PATH=${EBFM_COMIN_PREFIX}${CMAKE_PREFIX_PATH:+:${CMAKE_PREFIX_PATH}}

if test -f "${EBFM_COMIN_PREFIX}/bin/activate"; then
  # shellcheck disable=SC1091
  source "${EBFM_COMIN_PREFIX}/bin/activate"
fi
