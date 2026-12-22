#!/bin/bash
# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

# Configures ICON in ${ICON_BUILD_DIR} against the YAC, yaxt, ComIn and MTIME
# in ${EBFM_COMIN_PREFIX} (see build_dependencies.sh), so that ICON and the
# plugin share one YAC and one ComIn. Run it with an environment script
# sourced, then build with make:
#
#   source path/to/your_env.sh
#   env/configure_icon.sh [configure arguments ...]
#   make -C "${ICON_BUILD_DIR}" -j 8
#
# ICON's configure takes external libraries from FCFLAGS, LDFLAGS and LIBS.
# With an external YAC it requires an external MTIME as well.

set -eu

: "${EBFM_COMIN_PREFIX:?source an environment script first}"
: "${ICON_SRC_DIR:?set it to the ICON source directory}"
: "${ICON_BUILD_DIR:?set it to the ICON build directory}"

prefix=${EBFM_COMIN_PREFIX}
yac_libs=$(PKG_CONFIG_PATH="${prefix}/lib/pkgconfig" pkg-config --libs yac-mci)

# Setting FCFLAGS or LIBS replaces the defaults of config/generic/gcc, so they
# are spelled out here. YAC comes last, so that ICON takes MTIME from libmtime
# and not from YAC's own copy.
export FCFLAGS=${FCFLAGS:-"-O2 -g1 -fbacktrace -I${prefix}/include"}
export LDFLAGS="${LDFLAGS:-} -L${prefix}/lib -Wl,-rpath,${prefix}/lib"
export LIBS=${LIBS:-"-lxml2 -lfyaml -leccodes -llapack -lblas -lnetcdff -lnetcdf -lstdc++ -lcomin -lmtime ${yac_libs}"}

mkdir -p "${ICON_BUILD_DIR}" && cd "${ICON_BUILD_DIR}"
"${ICON_SRC_DIR}/config/generic/gcc" \
  --with-external-yac --with-external-yaxt --with-external-mtime \
  --enable-comin=external \
  --disable-bundled-python \
  "$@"
