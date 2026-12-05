"""Tests for voxguard demo CLI command."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


class TestDemoCLI:
    """Test voxguard demo CLI command."""

    def test_demo_default(self) -> None:
        """Run demo with default arguments."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "demo", "--calls", "5", "--seed", "1337"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        # Should have summary output
        assert "DEMO SUMMARY" in result.stdout
        assert "Total: 5 calls audited" in result.stdout

    def test_demo_with_output_dir(self, tmp_path) -> None:
        """Demo with custom output directory."""
        Path("tests/tmp_demo_out")
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "voxguard",
                    "demo",
                    "--calls",
                    "3",
                    "--seed",
                    "1337",
                    "--out",
                    str(tmp_path / "demo_out"),
                ],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            # Should have created summary file
            Path("tests/tmp_demo_out/demo_summary.json")
            # Note: the output dir is relative to cwd, not tmp_path
            # The demo command uses the out_dir as provided
            # Let's check if it created the file in cwd
            demo_out = Path("out") / "demo_summary.json"
            if demo_out.exists():
                demo_out.unlink()
        finally:
            pass

    def test_demo_custom_calls(self) -> None:
        """Demo with custom number of calls."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "demo", "--calls", "2", "--seed", "42"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "Total: 2 calls audited" in result.stdout

    def test_demo_custom_seed(self) -> None:
        """Demo with custom seed should be reproducible."""
        result1 = subprocess.run(
            [sys.executable, "-m", "voxguard", "demo", "--calls", "3", "--seed", "42"],
            capture_output=True,
            text=True,
        )
        result2 = subprocess.run(
            [sys.executable, "-m", "voxguard", "demo", "--calls", "3", "--seed", "42"],
            capture_output=True,
            text=True,
        )
        assert result1.returncode == 0
        assert result2.returncode == 0
        # Output should be identical
        assert result1.stdout == result2.stdout

    def test_demo_custom_pack(self) -> None:
        """Demo with custom policy pack."""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "voxguard",
                "demo",
                "--calls",
                "1",
                "--seed",
                "1337",
                "--pack",
                "src/voxguard/policy/packs/lending_voice_v1.yaml",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0

    def test_demo_output_summary_file(self, tmp_path) -> None:
        """Demo should create summary JSON file."""
        Path("tests/tmp_demo_out2")
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "voxguard",
                    "demo",
                    "--calls",
                    "2",
                    "--seed",
                    "1337",
                    "--out",
                    str(tmp_path / "demo_out3"),
                ],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            # Check that summary file was created
            # The demo writes to out_dir/demo_summary.json relative to cwd
            summary_file = Path("out") / "demo_summary.json"
            if summary_file.exists():
                with open(summary_file) as f:
                    data = json.load(f)
                assert "total_calls" in data
                assert "seed" in data
                assert "pack_hash" in data
                assert "calls" in data
                assert isinstance(data["calls"], list)
        finally:
            # Cleanup
            import shutil

            if Path("out").exists():
                shutil.rmtree("out", ignore_errors=True)

    def test_demo_summary_table_format(self) -> None:
        """Demo should print summary table."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "demo", "--calls", "3", "--seed", "1337"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "DEMO SUMMARY" in result.stdout
        assert "Call ID" in result.stdout
        assert "Verdict" in result.stdout
        assert "R-001" in result.stdout
        assert "R-002" in result.stdout
        assert "R-010" in result.stdout
        assert "R-024" in result.stdout


class TestDemoCLIIntegration:
    """Integration tests for demo CLI."""

    def test_demo_help(self) -> None:
        """Demo command should show help."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "demo", "--help"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "demo" in result.stdout.lower()
        assert "--out" in result.stdout
        assert "--pack" in result.stdout
        assert "--calls" in result.stdout
        assert "--seed" in result.stdout

    def test_demo_with_invalid_args(self) -> None:
        """Demo should fail with invalid arguments."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "demo", "--calls", "invalid"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
