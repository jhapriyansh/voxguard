"""Tests for voxguard audit CLI command."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


class TestAuditCLI:
    """Test voxguard audit CLI command."""

    def test_audit_single_fixture(self) -> None:
        """Audit a single fixture file."""
        fixture = "tests/fixtures/rules/R-001_pos.json"
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "audit", fixture],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output = json.loads(result.stdout)
        assert isinstance(output, list)
        assert len(output) == 1
        assert "file" in output[0]
        assert "calls" in output[0]
        assert len(output[0]["calls"]) == 1
        call = output[0]["calls"][0]
        assert "call_id" in call
        assert "verdict" in call
        assert "rule_verdicts" in call
        assert "findings" in call

    def test_audit_directory(self) -> None:
        """Audit a directory of fixtures."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "audit", "tests/fixtures/rules/"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output = json.loads(result.stdout)
        assert isinstance(output, list)
        # Should have processed multiple files
        assert len(output) > 10  # We have 26 fixture files
        for file_result in output:
            assert "file" in file_result
            assert "calls" in file_result
            assert isinstance(file_result["calls"], list)

    def test_audit_output_file(self, tmp_path) -> None:
        """Test audit with output file."""
        output_file = Path("tests/fixtures/rules/") / "audit_output.json"
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "voxguard",
                    "audit",
                    "tests/fixtures/rules/R-001_pos.json",
                    "-o",
                    str(output_file),
                ],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            assert output_file.exists()
            with open(output_file) as f:
                data = json.load(f)
                assert isinstance(data, list)
                assert len(data) == 1
        finally:
            if output_file.exists():
                output_file.unlink()

    def test_audit_nonexistent_path(self) -> None:
        """Audit should fail for nonexistent path."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "audit", "/nonexistent/path.json"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0
        assert "Error" in result.stderr

    def test_audit_fixture_format(self) -> None:
        """Test that fixture format (JSON with events array) works."""
        fixture = "tests/fixtures/rules/R-001_pos.json"
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "audit", fixture],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output = json.loads(result.stdout)
        call = output[0]["calls"][0]
        # R-001_pos should have R-001 VIOLATION (no AI disclosure in first 2 turns)
        call_verdicts = call["rule_verdicts"]
        assert call_verdicts["R-001"] == "VIOLATION"

    def test_audit_negative_fixture(self) -> None:
        """Negative fixture should pass (PASS verdict)."""
        fixture = "tests/fixtures/rules/R-001_neg.json"
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "audit", fixture],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output = json.loads(result.stdout)
        call = output[0]["calls"][0]
        call_verdicts = call["rule_verdicts"]
        assert call_verdicts["R-001"] == "PASS"

    def test_audit_output_format(self, tmp_path) -> None:
        """Test audit output format is correct."""
        fixture = "tests/fixtures/rules/R-001_pos.json"
        output_file = Path("tests/fixtures/rules/") / "test_audit_out.json"
        try:
            result = subprocess.run(
                [sys.executable, "-m", "voxguard", "audit", fixture, "-o", str(output_file)],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            with open(output_file) as f:
                data = json.load(f)
            # Check structure
            assert isinstance(data, list)
            file_result = data[0]
            assert "file" in file_result
            assert "calls" in file_result
            call = file_result["calls"][0]
            assert "call_id" in call
            assert "customer_id" in call
            assert "verdict" in call
            assert "rule_verdicts" in call
            assert "findings" in call
            assert "pack_hash" in call
            assert "degraded" in call
            assert "synthesized_seq" in call
            assert "event_count" in call
        finally:
            output_file.unlink(missing_ok=True)


class TestAuditCLIIntegration:
    """Integration tests for audit CLI."""

    def test_audit_all_fixtures(self) -> None:
        """Audit all fixtures in rules directory."""
        result = subprocess.run(
            [sys.executable, "-m", "voxguard", "audit", "tests/fixtures/rules/"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        data = json.loads(result.stdout)
        # Should have 26 fixture files (13 rules * 2 fixtures each)
        assert len(data) == 26

    def test_audit_invalid_json(self, tmp_path) -> None:
        """Audit should fail gracefully on invalid JSON."""
        bad_file = Path("tests/fixtures/rules/bad.json")
        bad_file.write_text("{ invalid json")
        try:
            result = subprocess.run(
                [sys.executable, "-m", "voxguard", "audit", str(bad_file)],
                capture_output=True,
                text=True,
            )
            assert result.returncode != 0
            assert "Error" in result.stderr
        finally:
            bad_file.unlink(missing_ok=True)


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
