# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Tests of the plugin's coupling layer against YAC, without ICON and ComIn.

`test/yac/icon_standin.py` runs the coupling layer as ICON and ComIn would,
`test/replay/ebfm_standin.py` receives as EBFM, both in one MPI job. They use
the coupling configurations of the replay tests. Skipped unless the `yac`
Python package and `mpiexec` are available.
"""

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TEST_DIR = Path(__file__).resolve().parents[1]
ICON = TEST_DIR / "yac" / "icon_standin.py"
EBFM = TEST_DIR / "replay" / "ebfm_standin.py"
CONFIGS = TEST_DIR / "replay"

pytestmark = [
    pytest.mark.skipif(importlib.util.find_spec("yac") is None,
                       reason="yac not installed"),
    pytest.mark.skipif(shutil.which("mpiexec") is None,
                       reason="mpiexec not available"),
]


def run(*commands: list[str]) -> subprocess.CompletedProcess:
    """Runs the commands as the programs of one MPI job, one process each."""
    launch = ["mpiexec"]
    for i, command in enumerate(commands):
        launch += ([":"] if i else []) + ["-n", "1", *command]
    return subprocess.run(launch, capture_output=True, text=True, timeout=300)


def test_every_field_arrives_unchanged_at_every_exchange():
    config = str(CONFIGS / "coupling.yaml")
    result = run([sys.executable, str(ICON), config],
                 [sys.executable, str(EBFM), config, "--expect", "5"])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "received 5 exchanges" in result.stdout


def test_nothing_coupled_is_a_configuration_error():
    result = run([sys.executable, str(ICON)])
    assert result.returncode != 0
    assert "no couple takes any field of ebfm_comin" in (
        result.stdout + result.stderr)


def test_source_lag_other_than_1_is_caught_at_the_first_exchange():
    config = str(CONFIGS / "coupling_src_lag0.yaml")
    result = run([sys.executable, str(ICON), config],
                 [sys.executable, str(EBFM), config, "--expect", "5"])
    assert result.returncode != 0
    assert "the source lag of the couple must be 1" in (
        result.stdout + result.stderr)
