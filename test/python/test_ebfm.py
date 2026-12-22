# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

"""Integration test of the plugin's coupling with the real EBFM, through YAC.

`test/yac/icon_standin.py` runs the plugin's coupling as ICON and ComIn would;
EBFM (its `ebfm` command) receives the forcing on its Greenland example mesh
for 5 coupling steps, with `examples/coupling.yaml`. The mesh is downloaded
once into pytest's cache, from EBFM's repository at the release installed.
Skipped unless the `yac` Python package, `mpiexec` and EBFM are available.
"""

import importlib.metadata
import importlib.util
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ICON = REPO / "test" / "yac" / "icon_standin.py"
CONFIG = REPO / "examples" / "coupling.yaml"

MESH_FILES = ("mesh.header", "mesh.nodes", "mesh.elements", "mesh.boundary")

pytestmark = [
    pytest.mark.skipif(importlib.util.find_spec("yac") is None,
                       reason="yac not installed"),
    pytest.mark.skipif(shutil.which("mpiexec") is None,
                       reason="mpiexec not available"),
    pytest.mark.skipif(shutil.which("ebfm") is None,
                       reason="EBFM not installed"),
]


@pytest.fixture(scope="session")
def ebfm_mesh(request) -> Path:
    """EBFM's Greenland example mesh (Elmer format, in Git LFS)."""
    version = importlib.metadata.version("EBFM")
    directory = request.config.cache.mkdir(f"ebfm_mesh_{version}")
    url = ("https://media.githubusercontent.com/media/EBFMorg/EBFM/"
           f"v{version}/examples/greenland_mesh_v0/MESH")
    for name in MESH_FILES:
        if not (directory / name).exists():
            urllib.request.urlretrieve(f"{url}/{name}", directory / name)
    return directory


def test_ebfm_runs_with_the_forcing_of_the_plugin(tmp_path, ebfm_mesh):
    # EBFM writes its output to Output/; the configuration dumps to out/.
    (tmp_path / "out").mkdir()
    launch = [
        "mpiexec", "-n", "1", sys.executable, str(ICON), str(CONFIG), ":",
        "-n", "1", shutil.which("ebfm"),
        "--elmer-mesh", str(ebfm_mesh), "--elmer-mesh-crs-epsg", "3413",
        "--coupler-config", str(CONFIG), "--couple-to-icon-atmo",
        "--no-shading", "--start-time", "2014-06-01T00:00:00",
        "--end-time", "2014-06-01T00:25:00", "--time-step", "PT5M"]
    result = subprocess.run(launch, cwd=tmp_path, capture_output=True,
                            text=True, timeout=900)
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "Time step 5 of 5" in output
    assert "Time loop completed" in output
