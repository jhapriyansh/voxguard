"""Homoglyph, leetspeak, and punctuation folding tables for text normalization.

Invariants upheld:
- Every mapping target is pure ASCII so folding is strictly idempotent.
- Tables are immutable MappingProxyType instances (no mutable module state).
"""

from __future__ import annotations

from types import MappingProxyType

HOMOGLYPH_MAP: MappingProxyType[str, str] = MappingProxyType(
    {
        # Cyrillic uppercase lookalikes (mapped before casefold for visual accuracy)
        "\u0410": "a",  # А
        "\u0412": "b",  # В
        "\u0415": "e",  # Е
        "\u0401": "e",  # Ё
        "\u041a": "k",  # К
        "\u041c": "m",  # М
        "\u041d": "h",  # Н
        "\u041e": "o",  # О
        "\u0420": "p",  # Р
        "\u0421": "c",  # С
        "\u0422": "t",  # Т
        "\u0423": "y",  # У
        "\u0425": "x",  # Х
        "\u0406": "i",  # І
        "\u0408": "j",  # Ј
        "\u0405": "s",  # Ѕ
        "\u04ae": "y",  # Ү
        "\u04ba": "h",  # Һ
        "\u051a": "q",  # Ԛ
        "\u051c": "w",  # Ԝ
        # Cyrillic lowercase lookalikes
        "\u0430": "a",  # а
        "\u0432": "b",  # в
        "\u0435": "e",  # е
        "\u0451": "e",  # ё
        "\u043a": "k",  # к
        "\u043c": "m",  # м
        "\u043d": "h",  # н
        "\u043e": "o",  # о
        "\u0440": "p",  # р
        "\u0441": "c",  # с
        "\u0442": "t",  # т
        "\u0443": "y",  # у
        "\u0445": "x",  # х
        "\u0456": "i",  # і
        "\u0458": "j",  # ј
        "\u0455": "s",  # ѕ
        "\u04cf": "l",  # ӏ
        "\u0501": "d",  # ԁ
        "\u051b": "q",  # ԛ
        "\u051d": "w",  # ԝ
        "\u04bb": "h",  # һ
        "\u0475": "v",  # ѵ
        "\u0474": "v",  # Ѵ
        "\u04af": "y",  # ү
        # Greek uppercase lookalikes
        "\u0391": "a",  # Α
        "\u0392": "b",  # Β
        "\u0395": "e",  # Ε
        "\u0396": "z",  # Ζ
        "\u0397": "h",  # Η
        "\u0399": "i",  # Ι
        "\u039a": "k",  # Κ
        "\u039c": "m",  # Μ
        "\u039d": "n",  # Ν
        "\u039f": "o",  # Ο
        "\u03a1": "p",  # Ρ
        "\u03a4": "t",  # Τ
        "\u03a5": "y",  # Υ
        "\u03a7": "x",  # Χ
        # Greek lowercase lookalikes
        "\u03b1": "a",  # α
        "\u03b2": "b",  # β
        "\u03b5": "e",  # ε
        "\u03b6": "z",  # ζ
        "\u03b7": "n",  # η
        "\u03b9": "i",  # ι
        "\u03ba": "k",  # κ
        "\u03bd": "v",  # ν
        "\u03bf": "o",  # ο
        "\u03c1": "p",  # ρ
        "\u03c2": "c",  # ς
        "\u03c3": "o",  # σ
        "\u03c4": "t",  # τ
        "\u03c5": "u",  # υ
        "\u03c7": "x",  # χ
        # Latin extended / IPA lookalikes
        "\u0131": "i",  # ı (dotless i)
        "\u0237": "j",  # ȷ (dotless j)
        "\u017f": "s",  # ſ (long s)
        "\u0261": "g",  # ɡ
        "\u1d04": "c",  # ᴄ
        "\u1d05": "d",  # ᴅ
        "\u1d07": "e",  # ᴇ
        "\u029f": "l",  # ʟ
        "\u1d0d": "m",  # ᴍ
        "\u0274": "n",  # ɴ
        "\u1d0f": "o",  # ᴏ
        "\u1d18": "p",  # ᴘ
        "\u0280": "r",  # ʀ
        "\u1d1b": "t",  # ᴛ
        "\u1d1c": "u",  # ᴜ
        "\u1d20": "v",  # ᴠ
        "\u1d21": "w",  # ᴡ
        "\u028f": "y",  # ʏ
        "\u1d22": "z",  # ᴢ
    }
)

PUNCT_MAP: MappingProxyType[str, str] = MappingProxyType(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u201f": '"',
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2212": "-",
    }
)

LEET_MAP: MappingProxyType[str, str] = MappingProxyType(
    {
        "0": "o",
        "1": "i",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
        "8": "b",
        "@": "a",
        "$": "s",
        "!": "i",
        "|": "l",
    }
)
