"""Input format autodetection and schema adapters for VoxGuard.

Invariants upheld:
- Supports canonical JSONL, generic transcripts, OpenAI-chat, and Ultravox-style calls.
- Synthesized sequences are flagged with ``synthesized_seq=True``.
"""

from voxguard.schema.adapters.detect import (
    InputFormat,
    detect_format,
    detect_format_from_object,
)
from voxguard.schema.adapters.formats import (
    AdaptOutput,
    adapt_file,
    adapt_text,
)

__all__ = [
    "AdaptOutput",
    "InputFormat",
    "adapt_file",
    "adapt_text",
    "detect_format",
    "detect_format_from_object",
]
