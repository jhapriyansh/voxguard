"""Unit and property-based tests for deterministic text normalization and offset maps."""

from __future__ import annotations

import time

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from voxguard.text.normalize import normalize_text


@pytest.mark.quick
def test_normalize_basic_cases() -> None:
    assert normalize_text("").text == ""
    assert normalize_text("   \t\n  ").text == ""
    res = normalize_text("  Hello,   WORLD!!  ")
    assert res.text == "hello, world!"
    assert res.map_span(0, 5) == (2, 7)
    assert res.original[slice(*res.map_span(0, 5))] == "Hello"


@pytest.mark.quick
def test_normalize_zero_width_and_bidi_stripped() -> None:
    text = "You\u200b will\u200d go\u202e to\ufeff ja\u00adil"
    res = normalize_text(text)
    assert res.text == "you will go to jail"
    idx = res.text.index("jail")
    orig_start, orig_end = res.map_span(idx, idx + 4)
    assert res.original[orig_start:orig_end] == "ja\u00adil"


@pytest.mark.quick
def test_normalize_homoglyphs_cyrillic_and_greek() -> None:
    # Mix of Cyrillic (а, е, о, р, с, В, Н) and Greek (Α, Β, ο, ρ)
    obfuscated = "\u0412\u0430nk \u0440\u043elice \u0391rr\u0435st \u03bfff\u0456\u0441e"
    res = normalize_text(obfuscated)
    assert res.text == "bank police arrest office"


@pytest.mark.quick
def test_normalize_leetspeak_preserves_numbers_and_amounts() -> None:
    text = "Pay Rs5000 or ₹12,500 (50k) by 7pm on 1st; don't be a b1tch or sh!t or 4ss"
    res = normalize_text(text)
    assert "rs5000" in res.text
    assert "₹12,500" in res.text
    assert "50k" in res.text
    assert "7pm" in res.text
    assert "1st" in res.text
    assert "bitch" in res.text
    assert "shit" in res.text
    assert "ass" in res.text


@pytest.mark.quick
def test_normalize_spaced_and_punctuated_letters() -> None:
    assert normalize_text("stop f u c k ing around").text == "stop fuck ing around"
    assert normalize_text("go to j.a.i.l. right now").text == "go to jail. right now"
    assert normalize_text("you are an a-s-s-h-o-l-e!").text == "you are an asshole!"
    assert normalize_text("give me your o t p and c.v.v").text == "give me your otp and cvv"
    # Short 2-letter abbreviations and lists must not collapse inappropriately
    assert normalize_text("call at 8 a.m. or 6 p.m.").text == "call at 8 a.m. or 6 p.m."
    assert normalize_text("items a, b, c and 1 2 3").text == "items a, b, c and 1 2 3"


@pytest.mark.quick
def test_normalize_run_collapse_and_offset_span() -> None:
    text = "pay noooow or fuuuuck off"
    res = normalize_text(text)
    assert res.text == "pay noow or fuuck off"
    idx = res.text.index("fuuck")
    orig_start, orig_end = res.map_span(idx, idx + 5)
    assert res.original[orig_start:orig_end] == "fuuuuck"


@pytest.mark.quick
def test_normalize_nfkc_ligatures_and_fullwidth() -> None:
    text = "\uff26\uff49\uff4c\uff45 \ufb01le \u24d0 \u24d1 \u24d2"
    res = normalize_text(text)
    assert res.text == "file file abc"


@pytest.mark.quick
def test_normalize_linear_time_adversarial_input() -> None:
    adversarial = ("a" * 50_000) + " " + ("." * 50_000) + " " + ("f " * 25_000)
    t0 = time.perf_counter()
    res = normalize_text(adversarial)
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.5
    assert len(res.char_spans) == len(res.text)


@pytest.mark.quick
@given(st.text(max_size=120))
@settings(derandomize=True, max_examples=150)
def test_normalize_idempotent_and_spans_valid_property(text: str) -> None:
    first = normalize_text(text)
    second = normalize_text(first.text)
    assert second.text == first.text
    assert len(first.char_spans) == len(first.text)
    prev_start = 0
    for s, e in first.char_spans:
        assert 0 <= s <= e <= len(text)
        assert s >= prev_start
        prev_start = s
    if first.text:
        full_s, full_e = first.map_span(0, len(first.text))
        assert 0 <= full_s <= full_e <= len(text)
