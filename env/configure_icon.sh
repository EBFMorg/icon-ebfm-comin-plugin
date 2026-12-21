#!/bin/bash
# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

# Configures ICON in ${ICON_BUILD_DIR} against the YAC, yaxt and ComIn in
# ${EBFM_COMIN_PREFIX} (see build_dependencies.sh), so that ICON and the
# plugin share one YAC and one ComIn. Run it with an environment script
# sourced, then build with make:
#
#   source env/local.sh
#   env/configure_icon.sh [configure arguments ...]
#   make -C "${ICON_BUILD_DIR}" -j 8
#
# Needs config/generic/gcc.external-yac-cmake in ${ICON_SRC_DIR}.

set -eu

: "${EBFM_COMIN_PREFIX:?source an environment script from env/ first}"

prefix=${EBFM_COMIN_PREFIX}

# The wrapper replaces its defaults for FCFLAGS and LIBS when they are set, so
# they are spelled out here with ComIn added.
export FCFLAGS=${FCFLAGS:-"-O2 -g1 -fbacktrace -I${prefix}/include"}
export LDFLAGS="${LDFLAGS:-} -L${prefix}/lib -Wl,-rpath,${prefix}/lib"
export LIBS=${LIBS:-"-lxml2 -lfyaml -leccodes -llapack -lblas -lnetcdff -lnetcdf -lstdc++ -lcomin"}

mkdir -p "${ICON_BUILD_DIR}" && cd "${ICON_BUILD_DIR}"
YAC_INSTALL_DIR=${prefix} \
  "${ICON_SRC_DIR}/config/generic/gcc.external-yac-cmake" \
  --with-external-yac --with-external-yaxt \
  --enable-comin=external \
  --enable-openmp \
  "$@"
