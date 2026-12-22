# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Replay tests: the plugin in ComIn's replay tool, against a stand-in for EBFM.

The replay tool replays ComIn's recording `test_nwp_R02B04` of an NWP run.
`test/replay/fake_icon_fields.py` provides the AES fields the plugin reads,
`test/replay/ebfm_standin.py` receives as EBFM. Needs ComIn (1.0, with its
Python adapter and replay tool) built against a shared YAC with Python
bindings in the prefix `EBFM_COMIN_PREFIX`, as `env/build_dependencies.sh`
builds it; skipped otherwise. The first run downloads the recording into
pytest's cache.
"""

import hashlib
import os
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "python" / "ebfm_comin_plugin.py"
REPLAY_DIR = REPO / "test" / "replay"

PREFIX = Path(os.environ.get("EBFM_COMIN_PREFIX", "/nonexistent"))
COMIN_REPLAY = PREFIX / "bin" / "comin_replay"
PYTHON_ADAPTER = PREFIX / "lib" / "libpython_adapter.so"
VAR_REPLAY_PLUGIN = PREFIX / "lib" / "libcomin_var_replay_plugin.so"
PYTHON = PREFIX / "bin" / "python"

#: The recording, as ComIn's own tests download it
#: (cmake/Scripts/predef_replay_data.cmake)
DATA_NAME = "test_nwp_R02B04"
DATA_MD5 = "f7736f1a7c5917468005bad5714beeb5"
DATA_URL = ("https://gitlab.dkrz.de/api/v4/projects/139706/packages/generic/"
            f"replay_data/1/{DATA_MD5}_{DATA_NAME}.tar.gz")

#: Length of the character variables of ComIn's `comin_plugin_nml`
MAX_NML_STRING = 256

pytestmark = [
    pytest.mark.skipif(
        not all(path.exists() for path in (COMIN_REPLAY, PYTHON_ADAPTER,
                                           VAR_REPLAY_PLUGIN, PYTHON)),
        reason="no ComIn replay tool and Python adapter in EBFM_COMIN_PREFIX"),
    pytest.mark.skipif(shutil.which("mpiexec") is None,
                       reason="mpiexec not available"),
]


@pytest.fixture(scope="session")
def replay_data(request) -> Path:
    """The directory of the recording, downloaded once into pytest's cache."""
    directory = request.config.cache.mkdir("replay_data") / DATA_NAME
    if not (directory / "vars_0.nc").exists():
        archive = directory.with_suffix(".tar.gz")
        urllib.request.urlretrieve(DATA_URL, archive)
        md5 = hashlib.md5(archive.read_bytes()).hexdigest()
        assert md5 == DATA_MD5, f"{archive} has MD5 {md5}, expected {DATA_MD5}"
        directory.mkdir(exist_ok=True)
        with tarfile.open(archive) as tar:
            tar.extractall(directory, filter="data")
        archive.unlink()
    return directory


def plugin_nml(name: str, library: Path, options: str) -> str:
    assert len(options) <= MAX_NML_STRING, (
        f"options of plugin {name} longer than {MAX_NML_STRING} characters")
    return (f"&comin_plugin_nml\n  name = \"{name}\"\n"
            f"  plugin_library = \"{library}\"\n  options = \"{options}\"\n/\n")


def run_replay(rundir: Path, replay_data: Path,
               config: str | None = None) -> subprocess.CompletedProcess:
    """Runs the replay tool with the plugin, and the stand-in for EBFM if
    `config`, a coupling configuration in test/replay, is given."""
    (rundir / "replay.nml").write_text(
        f"&replay_tool_nml\n  replay_data_path = \"{replay_data}/\"\n"
        "  allow_partial = .FALSE.\n/\n"
        + plugin_nml("comin_var_replay_plugin", VAR_REPLAY_PLUGIN,
                     f"{replay_data}/vars_")
        + plugin_nml("fake_icon_fields", PYTHON_ADAPTER,
                     f"{REPLAY_DIR / 'fake_icon_fields.py'} {REPO / 'python'}")
        + plugin_nml("ebfm_comin", PYTHON_ADAPTER, str(PLUGIN)))
    (rundir / "output").mkdir()
    command = ["mpiexec", "-n", "1", str(COMIN_REPLAY), "replay.nml"]
    if config:
        command += [":", "-n", "1", str(PYTHON),
                    str(REPLAY_DIR / "ebfm_standin.py"),
                    str(REPLAY_DIR / config), "--expect", "5"]
    return subprocess.run(command, cwd=rundir, capture_output=True, text=True,
                          timeout=300)


def test_every_field_arrives_unchanged_at_every_exchange(tmp_path, replay_data):
    result = run_replay(tmp_path, replay_data, "coupling.yaml")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "received 5 exchanges" in result.stdout


def test_nothing_coupled_is_a_configuration_error(tmp_path, replay_data):
    result = run_replay(tmp_path, replay_data)
    assert result.returncode != 0
    assert "no couple takes any field of ebfm_comin" in (
        result.stdout + result.stderr)


def test_source_lag_other_than_1_is_caught_at_the_first_exchange(
        tmp_path, replay_data):
    result = run_replay(tmp_path, replay_data, "coupling_src_lag0.yaml")
    assert result.returncode != 0
    assert "the source lag of the couple must be 1" in (
        result.stdout + result.stderr)
