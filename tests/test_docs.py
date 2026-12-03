"""Documentation validation tests (word count, forbidden tokens, README invariants)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

# Forbidden stand-in tokens in shipped documentation (outside docs/agent/ and templates).
FORBIDDEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bTODO\b"),
    re.compile(r"\bTBD\b"),
    re.compile(r"\bFIXME\b"),
    re.compile(r"\bXXX\b"),
    re.compile(r"\blorem\b", re.IGNORECASE),
    re.compile(r"\bplaceholder\b", re.IGNORECASE),
)

REQUIRED_SUBMISSION_SECTIONS: tuple[str, ...] = (
    "1. Problem Definition",
    "2. Solution Approach",
    "3. User Interface Design",
    "4. System Architecture",
    "5. Invariants, Concurrency",
    "6. Empirical Benchmarks",
    "7. Trade-Off Analysis",
    "8. AI Assistance Audit Log",
)


def _iter_checked_doc_files() -> list[Path]:
    files: list[Path] = []
    for name in ("README.md", "SUBMISSION.md"):
        candidate = REPO_ROOT / name
        if candidate.exists():
            files.append(candidate)
    docs_dir = REPO_ROOT / "docs"
    if docs_dir.exists():
        for md_file in sorted(docs_dir.glob("*.md")):
            if md_file.name == "SUBMISSION.template.md":
                continue
            files.append(md_file)
    return files


@pytest.mark.quick
def test_docs_have_no_forbidden_placeholders() -> None:
    checked = _iter_checked_doc_files()
    assert len(checked) >= 2, "Expected README.md and docs/*.md to exist"
    for path in checked:
        text = path.read_text(encoding="utf-8")
        for pattern in FORBIDDEN_PATTERNS:
            match = pattern.search(text)
            assert match is None, f"Forbidden token {match.group(0)!r} found in {path.name}"


@pytest.mark.quick
def test_readme_contains_single_run_command() -> None:
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "make run" in readme


@pytest.mark.quick
def test_docs_linkage_files_exist() -> None:
    assert (REPO_ROOT / "docs" / "REPO_MAP.md").exists()
    assert (REPO_ROOT / "docs" / "LIMITATIONS.md").exists()
    assert (REPO_ROOT / "docs" / "SUBMISSION.template.md").exists()
    assert (REPO_ROOT / "docs" / "agent" / "DECISIONS.md").exists()
    repo_map = (REPO_ROOT / "docs" / "REPO_MAP.md").read_text(encoding="utf-8")
    assert "DECISIONS.md" in repo_map


def validate_submission_text(text: str) -> list[str]:
    """Return validation errors for a rendered SUBMISSION.md body."""
    errors: list[str] = []
    words = re.findall(r"\S+", text)
    if len(words) > 800:
        errors.append(f"SUBMISSION.md has {len(words)} words (limit 800)")
    if re.search(r"<[A-Z0-9_ ]{2,}>", text):
        errors.append("Unrendered template token in SUBMISSION.md")
    for pattern in FORBIDDEN_PATTERNS:
        match = pattern.search(text)
        if match is not None:
            errors.append(f"Forbidden token {match.group(0)!r} found")
    for heading in REQUIRED_SUBMISSION_SECTIONS:
        if heading not in text:
            errors.append(f"Missing required section {heading!r} in SUBMISSION.md")
    return errors


@pytest.mark.quick
def test_validate_submission_text_catches_errors() -> None:
    valid = "\n".join(f"## {h}\nValid concise text." for h in REQUIRED_SUBMISSION_SECTIONS)
    assert validate_submission_text(valid) == []

    too_long = valid + " " + " ".join(["word"] * 800)
    assert any("limit 800" in err for err in validate_submission_text(too_long))

    unrendered = valid + "\nTarget Commit Hash: <CODE_COMPLETE_SHA>"
    assert any("Unrendered template token" in err for err in validate_submission_text(unrendered))


@pytest.mark.quick
def test_submission_word_count_and_sections_when_present() -> None:
    submission_path = REPO_ROOT / "SUBMISSION.md"
    if not submission_path.exists():
        pytest.skip("SUBMISSION.md is rendered at M10")
    text = submission_path.read_text(encoding="utf-8")
    errors = validate_submission_text(text)
    assert not errors, "; ".join(errors)
