# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

# Build and run settings for the GitHub Actions runner (Ubuntu with the
# system's OpenMPI), see .github/workflows/ctest.yaml. The workflow clones the
# sources into ${GITHUB_WORKSPACE}/deps/src.

deps=${GITHUB_WORKSPACE:?}/deps

export EBFM_COMIN_PREFIX=${deps}/prefix
export YAXT_SRC_DIR=${deps}/src/yaxt
export YAC_SRC_DIR=${deps}/src/yac
export COMIN_SRC_DIR=${deps}/src/comin

export CC=mpicc
export CXX=mpicxx
export FC=mpif90
export MPI_LAUNCH="mpiexec --oversubscribe"
export PYTHON_BASE=/usr/bin/python3

export YAC_INSTALL_DIR=${EBFM_COMIN_PREFIX}
export PKG_CONFIG_PATH=${EBFM_COMIN_PREFIX}/lib/pkgconfig${PKG_CONFIG_PATH:+:${PKG_CONFIG_PATH}}
export CMAKE_PREFIX_PATH=${EBFM_COMIN_PREFIX}${CMAKE_PREFIX_PATH:+:${CMAKE_PREFIX_PATH}}

if test -f "${EBFM_COMIN_PREFIX}/bin/activate"; then
  # shellcheck disable=SC1091
  source "${EBFM_COMIN_PREFIX}/bin/activate"
fi
