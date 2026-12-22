# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

# The plugin is pure Python and needs no build. This project only sets up its
# tests: the unit tests of the coupling layer, and replay tests that run the
# plugin in ComIn's replay tool against a stand-in for EBFM.

cmake_minimum_required(VERSION 3.18)
project(ebfm_comin
  VERSION 0.0.1
  LANGUAGES C
)

include(CTest)

find_package(Python3 REQUIRED COMPONENTS Interpreter)
find_package(MPI REQUIRED COMPONENTS C)
find_package(ComIn REQUIRED)

find_library(COMIN_PYTHON_ADAPTER python_adapter
  HINTS "${ComIn_DIR}/plugins/python_adapter"
  DOC "ComIn's Python adapter (libpython_adapter.so)"
  REQUIRED
)

set(PLUGIN_SCRIPT "${CMAKE_CURRENT_SOURCE_DIR}/python/ebfm_comin_plugin.py")
set(REPLAY_DIR "${CMAKE_CURRENT_SOURCE_DIR}/test/replay")
set(STANDIN "${Python3_EXECUTABLE} ${REPLAY_DIR}/ebfm_standin.py")

add_test(
  NAME coupling_layer_unit_tests
  COMMAND "${Python3_EXECUTABLE}" -m unittest discover
          -s "${CMAKE_CURRENT_SOURCE_DIR}/test/python"
)

# Adds a replay test with the plugin and the plugin providing its input
function(add_plugin_replay_test name)
  comin_add_replay_test(
    NAME ${name}
    REPLAY_DATA test_nwp_R02B04
    NUM_PROCS 1
  )
  comin_test_add_plugin(
    TEST ${name}
    NAME "fake_icon_fields"
    PLUGIN_LIBRARY "${COMIN_PYTHON_ADAPTER}"
    OPTIONS "${REPLAY_DIR}/fake_icon_fields.py ${CMAKE_CURRENT_SOURCE_DIR}/python"
  )
  comin_test_add_plugin(
    TEST ${name}
    NAME "ebfm_comin"
    PLUGIN_LIBRARY "${COMIN_PYTHON_ADAPTER}"
    OPTIONS "${PLUGIN_SCRIPT}"
  )
endfunction()

## The plugin sends every field at every exchange, and EBFM's stand-in
## receives each value unchanged
add_plugin_replay_test(ebfm_comin_coupled)
comin_test_add_external_process(
  TEST ebfm_comin_coupled
  NUM_PROCS 1
  COMMAND "${STANDIN} ${REPLAY_DIR}/coupling.yaml --expect 5"
)

## A run with the plugin and nothing coupled to it is a configuration error
add_plugin_replay_test(ebfm_comin_uncoupled)
set_tests_properties(ebfm_comin_uncoupled PROPERTIES
  PASS_REGULAR_EXPRESSION "no couple takes any field of ebfm_comin"
)

## A source lag that does not match the plugin putting at the end of ICON's
## step is caught at the first exchange
add_plugin_replay_test(ebfm_comin_src_lag0)
comin_test_add_external_process(
  TEST ebfm_comin_src_lag0
  NUM_PROCS 1
  COMMAND "${STANDIN} ${REPLAY_DIR}/coupling_src_lag0.yaml --expect 5"
)
set_tests_properties(ebfm_comin_src_lag0 PROPERTIES
  PASS_REGULAR_EXPRESSION "the source lag of the couple must be 1"
)
