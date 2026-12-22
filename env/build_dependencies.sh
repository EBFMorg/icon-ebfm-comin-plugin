#!/bin/bash
# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

# Builds the dependencies of the plugin into ${EBFM_COMIN_PREFIX}, a Python
# venv: mpi4py, yaxt, YAC with its Python bindings, and ComIn with its Python
# adapter and replay tool. Run it with an environment script sourced:
#
#   source path/to/your_env.sh    # e.g. env/github.sh
#   env/build_dependencies.sh [step ...]
#
# Steps: venv yaxt yac comin (default: all, in this order). The build trees
# go to ${EBFM_COMIN_PREFIX}/build, so the source checkouts stay untouched.

set -eu

: "${EBFM_COMIN_PREFIX:?source an environment script from env/ first}"

prefix=${EBFM_COMIN_PREFIX}
build_root=${prefix}/build
jobs=${JOBS:-$(nproc)}

step_venv() {
  if test ! -f "${prefix}/bin/activate"; then
    "${PYTHON_BASE}" -m venv "${prefix}"
  fi
  # shellcheck disable=SC1091
  source "${prefix}/bin/activate"
  python -m pip install --upgrade pip
  python -m pip install numpy cython setuptools
  # mpi4py has to use the MPI of the run, not the one of a binary wheel
  python -m pip install --no-binary=mpi4py --no-cache-dir mpi4py
}

step_yaxt() {
  if test ! -x "${YAXT_SRC_DIR}/configure"; then
    (cd "${YAXT_SRC_DIR}" && ./scripts/reconfigure)
  fi
  mkdir -p "${build_root}/yaxt" && cd "${build_root}/yaxt"
  "${YAXT_SRC_DIR}/configure" --prefix="${prefix}" CC="${CC}" FC="${FC}" \
    --without-regard-for-quality
  make -j "${jobs}"
  make install
}

step_yac() {
  mkdir -p "${build_root}/yac" && cd "${build_root}/yac"
  cmake "${YAC_SRC_DIR}" \
    -DCMAKE_INSTALL_PREFIX="${prefix}" \
    -DCMAKE_PREFIX_PATH="${prefix}" \
    -DCMAKE_C_COMPILER="${CC}" \
    -DCMAKE_Fortran_COMPILER="${FC}" \
    -DYAC_ENABLE_PYTHON=ON \
    -DYAC_ENABLE_EXAMPLES=OFF \
    -DPython3_EXECUTABLE="${prefix}/bin/python"
  make -j "${jobs}"
  make install
  # The CMake build does not install the Python bindings; pip does.
  "${prefix}/bin/python" -m pip install --no-deps --no-build-isolation \
    "${build_root}/yac/python"
}

step_comin() {
  mkdir -p "${build_root}/comin" && cd "${build_root}/comin"
  cmake "${COMIN_SRC_DIR}" \
    -DCMAKE_INSTALL_PREFIX="${prefix}" \
    -DCMAKE_PREFIX_PATH="${prefix}" \
    -DCMAKE_C_COMPILER="${CC}" \
    -DCMAKE_CXX_COMPILER="${CXX}" \
    -DCMAKE_Fortran_COMPILER="${FC}" \
    -DCOMIN_ENABLE_PYTHON_ADAPTER=ON \
    -DCOMIN_ENABLE_REPLAY_TOOL=ON \
    -DCOMIN_ENABLE_YAC=ON \
    -DCOMIN_ENABLE_EXAMPLES=OFF \
    -DPython3_EXECUTABLE="${prefix}/bin/python"
  make -j "${jobs}"
  make install
}

steps=("$@")
if test ${#steps[@]} -eq 0; then
  steps=(venv yaxt yac comin)
fi
for step in "${steps[@]}"; do
  echo "=== ${step}"
  ( "step_${step}" )
done
