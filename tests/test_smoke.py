"""Smoke tests for the VoxGuard package and CLI entry point."""

from __future__ import annotations

import subprocess
import sys

import pytest

from voxguard import __version__
from voxguard.cli import main


@pytest.mark.quick
def test_version_string_is_defined() -> None:
    assert __version__ == "0.1.0"


@pytest.mark.quick
def test_cli_help_returns_zero() -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])
    assert exc_info.value.code == 0


@pytest.mark.quick
def test_module_entrypoint_version() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "voxguard", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert __version__ in proc.stdout
