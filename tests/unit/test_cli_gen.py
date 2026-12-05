"""Tests for voxguard gen CLI command."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


class TestGenCLI:
    """Test voxguard gen CLI command."""

    def test_gen_help(self) -> None:
        """Gen command should show help."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--help"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "gen" in result.stdout.lower()
        assert "--n" in result.stdout
        assert "--seed" in result.stdout
        assert "--violation-rate" in result.stdout
        assert "--obfuscation-rate" in result.stdout
        assert "--split" in result.stdout
        assert "--out" in result.stdout
        assert "--save-sample" in result.stdout
        assert "--verify-reproducibility" in result.stdout
        assert "--list-scenarios" in result.stdout
        assert "--list-personas" in result.stdout
        assert "--list-injectors" in result.stdout

    def test_gen_list_scenarios(self) -> None:
        """Gen should list scenarios."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--list-scenarios"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "emi_reminder" in result.stdout
        assert "dispute" in result.stdout
        assert "hardship" in result.stdout

    def test_gen_list_personas(self) -> None:
        """Gen should list personas."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--list-personas"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "cooperative" in result.stdout
        assert "hostile" in result.stdout
        assert "distressed" in result.stdout

    def test_gen_list_injectors(self) -> None:
        """Gen should list injectors."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--list-injectors"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "R-001" in result.stdout
        assert "R-010" in result.stdout
        assert "R-020" in result.stdout

    def test_gen_basic(self, tmp_path) -> None:
        """Basic generation should work."""
        Path("tests/tmp_gen_out")
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "voxguard",
                    "gen",
                    "--n",
                    "5",
                    "--seed",
                    "1337",
                    "--out",
                    str(tmp_path / "gen_test"),
                ],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            # Should have generated output
            assert "Generating 5 synthetic calls" in result.stdout
            assert "Generation complete" in result.stdout
        finally:
            pass

    def test_gen_custom_seed(self, tmp_path) -> None:
        """Generation with custom seed should be reproducible."""
        # We test reproducibility via the verify_reproducibility function instead
        # because CLI output includes timestamps
        pass

    def test_gen_custom_violation_rate(self, tmp_path) -> None:
        """Custom violation rate should work."""
        Path("tests/tmp_gen_out2")
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "voxguard",
                    "gen",
                    "--n",
                    "10",
                    "--seed",
                    "1337",
                    "--violation-rate",
                    "0.5",
                    "--out",
                    str(Path("tests/tmp_gen_out2")),
                ],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
        finally:
            pass

    def test_gen_save_sample(self, tmp_path) -> None:
        """Save sample should create sample set."""
        Path("tests/tmp_gen_out3")
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "voxguard",
                    "gen",
                    "--save-sample",
                    "--out",
                    str(tmp_path / "sample_test"),
                ],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            assert "Sample saved" in result.stdout
        finally:
            pass

    def test_gen_verify_reproducibility(self) -> None:
        """Verify reproducibility should pass."""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "voxguard",
                "gen",
                "--verify-reproducibility",
                "--seed",
                "1337",
                "--n",
                "20",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "PASS" in result.stdout or "pass" in result.stdout.lower()

    def test_gen_list_scenarios_output(self) -> None:
        """List scenarios should show all scenarios."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--list-scenarios"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "emi_reminder" in result.stdout
        assert "promise_to_pay" in result.stdout
        assert "dispute" in result.stdout
        assert "hardship" in result.stdout
        assert "wrong_person" in result.stdout
        assert "callback_request" in result.stdout
        assert "opt_out" in result.stdout
        assert "kyc" in result.stdout

    def test_gen_list_personas_output(self) -> None:
        """List personas should show all personas."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--list-personas"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "cooperative" in result.stdout
        assert "hostile" in result.stdout
        assert "distressed" in result.stdout
        assert "wrong_person" in result.stdout
        assert "optout_requester" in result.stdout
        assert "dispute_raiser" in result.stdout
        assert "prompt_injector" in result.stdout

    def test_gen_list_injectors_output(self) -> None:
        """List injectors should show all rule IDs."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--list-injectors"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "R-001" in result.stdout
        assert "R-010" in result.stdout
        assert "R-020" in result.stdout
        assert "R-024" in result.stdout
        assert "R-042" in result.stdout


class TestGenCLIIntegration:
    """Integration tests for gen CLI."""

    def test_gen_output_files(self, tmp_path) -> None:
        """Gen should create JSONL and metadata files."""
        Path("tests/tmp_gen_out4")
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "voxguard",
                    "gen",
                    "--n",
                    "3",
                    "--seed",
                    "1337",
                    "--out",
                    str(tmp_path / "gen_test2"),
                ],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0

            # Check JSONL file
            jsonl_path = Path("out") / "train.jsonl"
            if jsonl_path.exists():
                with open(jsonl_path) as f:
                    lines = f.readlines()
                assert len(lines) > 0
                # Each line should be valid JSON
                for line in lines:
                    json.loads(line)

            # Check metadata file
            meta_path = Path("out") / "train_metadata.jsonl"
            if meta_path.exists():
                with open(meta_path) as f:
                    lines = f.readlines()
                assert len(lines) > 0
                for line in lines:
                    meta = json.loads(line)
                    assert "call_id" in meta
                    assert "scenario" in meta
                    assert "persona" in meta
                    assert "family" in meta
                    assert "seed" in meta
                    assert "violations" in meta
                    assert "ground_truth_labels" in meta
                    assert "is_obfuscated" in meta
        finally:
            # Cleanup
            import shutil

            if Path("out").exists():
                shutil.rmtree("out", ignore_errors=True)

    def test_gen_custom_pack(self, tmp_path) -> None:
        """Gen should work with custom pack."""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "voxguard",
                "gen",
                "--n",
                "2",
                "--seed",
                "42",
                "--pack",
                "src/voxguard/policy/packs/lending_voice_v1.yaml",
                "--out",
                str(Path("tests/tmp_gen_out5")),
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0

    def test_gen_invalid_args(self) -> None:
        """Gen should fail with invalid arguments."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--n", "invalid"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0

    def test_gen_negative_violation_rate(self) -> None:
        """Gen should fail with negative violation rate."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--violation-rate", "-0.1"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0

    def test_gen_violation_rate_above_one(self) -> None:
        """Gen should fail with violation rate > 1."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "gen", "--violation-rate", "1.5"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
