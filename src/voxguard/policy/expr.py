"""Safe recursive-descent expression parser and evaluator (no eval/exec).

Supports:
- Literals: numbers (int/float), quoted strings, booleans (true/false), null/None, lists
- Dotted paths: e.g. ``flags.dnc``, ``crm.total_outstanding``, ``tool.args.amount``
- Operators: ``==``, ``!=``, ``<``, ``<=``, ``>``, ``>=``, ``in``, ``not in``,
  ``and``, ``or``, ``not``, ``(...)``

Invariants upheld:
- Never calls eval(), exec(), or arbitrary getattr().
- Rejects underscore-prefixed identifiers and enforces bounded recursion depth (INV-15).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
from typing import Any, Protocol

MAX_EXPR_DEPTH = 32
_KEYWORDS = frozenset({"and", "or", "not", "in", "true", "false", "null", "none"})


class ExprError(ValueError):
    """Raised when a policy expression fails lexing, parsing, or evaluation."""


class UnsafeExpressionError(ExprError):
    """Raised when an expression uses disallowed syntax or underscore identifiers."""


@dataclass(frozen=True, slots=True)
class _Tok:
    kind: str
    value: Any
    pos: int


def _read_string(src: str, start: int) -> tuple[_Tok, int]:
    quote = src[start]
    i = start + 1
    chars: list[str] = []
    while i < len(src):
        ch = src[i]
        if ch == "\\" and i + 1 < len(src):
            chars.append(src[i + 1])
            i += 2
            continue
        if ch == quote:
            return _Tok("LIT", "".join(chars), start), i + 1
        chars.append(ch)
        i += 1
    raise ExprError(f"Unterminated string literal at position {start}")


def _read_number(src: str, start: int) -> tuple[_Tok, int]:
    i = start + (1 if src[start] == "-" else 0)
    has_dot = False
    while i < len(src) and (src[i].isdigit() or (src[i] == "." and not has_dot)):
        if src[i] == ".":
            has_dot = True
        i += 1
    raw = src[start:i]
    if raw in {"-", "."}:
        raise ExprError(f"Invalid number at position {start}")
    val: int | float = float(raw) if has_dot else int(raw)
    return _Tok("LIT", val, start), i


def _read_ident(src: str, start: int) -> tuple[_Tok, int]:
    i = start
    while i < len(src) and (src[i].isalnum() or src[i] == "_"):
        i += 1
    word = src[start:i]
    if word.startswith("_"):
        raise UnsafeExpressionError(f"Disallowed identifier {word!r} at position {start}")
    low = word.lower()
    if low == "true":
        return _Tok("LIT", True, start), i
    if low == "false":
        return _Tok("LIT", False, start), i
    if low in {"null", "none"}:
        return _Tok("LIT", None, start), i
    if low in {"and", "or", "not", "in"}:
        return _Tok("KW", low, start), i
    return _Tok("IDENT", word, start), i


def _tokenize(src: str) -> list[_Tok]:
    tokens: list[_Tok] = []
    i = 0
    n = len(src)
    while i < n:
        ch = src[i]
        if ch.isspace():
            i += 1
            continue
        if ch in {"'", '"'}:
            tok, i = _read_string(src, i)
            tokens.append(tok)
        elif ch.isdigit() or (ch == "-" and i + 1 < n and src[i + 1].isdigit()):
            tok, i = _read_number(src, i)
            tokens.append(tok)
        elif ch.isalpha() or ch == "_":
            tok, i = _read_ident(src, i)
            tokens.append(tok)
        elif src[i : i + 2] in {"==", "!=", "<=", ">="}:
            tokens.append(_Tok("OP", src[i : i + 2], i))
            i += 2
        elif ch in {"<", ">"}:
            tokens.append(_Tok("OP", ch, i))
            i += 1
        elif ch in {"(", ")", "[", "]", ",", "."}:
            tokens.append(_Tok(ch, ch, i))
            i += 1
        else:
            raise UnsafeExpressionError(f"Unexpected character {ch!r} at position {i}")
    tokens.append(_Tok("EOF", None, n))
    return tokens


class ExprNode(Protocol):
    """Protocol for compiled policy expression AST nodes."""

    def eval(self, env: Mapping[str, Any]) -> Any:
        """Evaluate this AST node against ``env``."""
        ...


@dataclass(frozen=True, slots=True)
class LiteralNode:
    value: Any

    def eval(self, env: Mapping[str, Any]) -> Any:
        return self.value


@dataclass(frozen=True, slots=True)
class ListNode:
    items: tuple[ExprNode, ...]

    def eval(self, env: Mapping[str, Any]) -> tuple[Any, ...]:
        return tuple(item.eval(env) for item in self.items)


@dataclass(frozen=True, slots=True)
class PathNode:
    parts: tuple[str, ...]

    def eval(self, env: Mapping[str, Any]) -> Any:
        cur: Any = env
        for part in self.parts:
            if cur is None:
                return None
            if isinstance(cur, Mapping):
                if part not in cur:
                    return None
                cur = cur[part]
            elif is_dataclass(cur):
                valid_names = {f.name for f in fields(cur) if not f.name.startswith("_")}
                if part not in valid_names:
                    return None
                cur = getattr(cur, part)
            else:
                return None
        return cur


@dataclass(frozen=True, slots=True)
class NotNode:
    operand: ExprNode

    def eval(self, env: Mapping[str, Any]) -> bool:
        return not bool(self.operand.eval(env))


@dataclass(frozen=True, slots=True)
class BoolBinNode:
    op: str
    left: ExprNode
    right: ExprNode

    def eval(self, env: Mapping[str, Any]) -> bool:
        if self.op == "and":
            return bool(self.left.eval(env)) and bool(self.right.eval(env))
        return bool(self.left.eval(env)) or bool(self.right.eval(env))


@dataclass(frozen=True, slots=True)
class CompareNode:
    op: str
    left: ExprNode
    right: ExprNode

    def eval(self, env: Mapping[str, Any]) -> bool:
        lv = self.left.eval(env)
        rv = self.right.eval(env)
        if self.op == "==":
            return bool(lv == rv)
        if self.op == "!=":
            return bool(lv != rv)
        if self.op in {"in", "not in"}:
            contained = _safe_in(lv, rv)
            return contained if self.op == "in" else not contained
        if lv is None or rv is None:
            return False
        both_numbers = (
            isinstance(lv, (int, float))
            and isinstance(rv, (int, float))
            and not isinstance(lv, bool)
            and not isinstance(rv, bool)
        )
        if not both_numbers and (
            isinstance(lv, bool) or isinstance(rv, bool) or type(lv) is not type(rv)
        ):
            return False
        if self.op == "<":
            return bool(lv < rv)
        if self.op == "<=":
            return bool(lv <= rv)
        if self.op == ">":
            return bool(lv > rv)
        return bool(lv >= rv)


def _safe_in(needle: Any, haystack: Any) -> bool:
    if haystack is None:
        return False
    if isinstance(haystack, (tuple, list, set, frozenset, Mapping)):
        return needle in haystack
    if isinstance(haystack, str) and isinstance(needle, str):
        return needle in haystack
    raise ExprError(f"'in' requires a collection or string, got {type(haystack).__name__}")


class _Parser:
    __slots__ = ("_depth", "_pos", "_tokens")

    def __init__(self, tokens: list[_Tok]) -> None:
        self._tokens = tokens
        self._pos = 0
        self._depth = 0

    def _peek(self) -> _Tok:
        return self._tokens[self._pos]

    def _consume(self, kind: str | None = None, val: Any = None) -> _Tok:
        tok = self._tokens[self._pos]
        if kind is not None and tok.kind != kind:
            raise ExprError(f"Expected {kind}, got {tok.kind} ({tok.value!r}) at pos {tok.pos}")
        if val is not None and tok.value != val:
            raise ExprError(f"Expected {val!r}, got {tok.value!r} at pos {tok.pos}")
        self._pos += 1
        return tok

    def parse(self) -> ExprNode:
        node = self._parse_or()
        if self._peek().kind != "EOF":
            tok = self._peek()
            raise ExprError(f"Unexpected trailing token {tok.value!r} at pos {tok.pos}")
        return node

    def _parse_or(self) -> ExprNode:
        node = self._parse_and()
        while self._peek().kind == "KW" and self._peek().value == "or":
            self._consume()
            node = BoolBinNode("or", node, self._parse_and())
        return node

    def _parse_and(self) -> ExprNode:
        node = self._parse_not()
        while self._peek().kind == "KW" and self._peek().value == "and":
            self._consume()
            node = BoolBinNode("and", node, self._parse_not())
        return node

    def _parse_not(self) -> ExprNode:
        self._depth += 1
        if self._depth > MAX_EXPR_DEPTH:
            raise ExprError("Expression exceeds maximum nesting depth")
        try:
            if self._peek().kind == "KW" and self._peek().value == "not":
                self._consume()
                return NotNode(self._parse_not())
            return self._parse_cmp()
        finally:
            self._depth -= 1

    def _parse_cmp(self) -> ExprNode:
        left = self._parse_primary()
        tok = self._peek()
        if tok.kind == "OP":
            op = self._consume().value
            return CompareNode(op, left, self._parse_primary())
        if tok.kind == "KW" and tok.value == "in":
            self._consume()
            return CompareNode("in", left, self._parse_primary())
        if (
            tok.kind == "KW"
            and tok.value == "not"
            and self._tokens[self._pos + 1].kind == "KW"
            and self._tokens[self._pos + 1].value == "in"
        ):
            self._consume()
            self._consume()
            return CompareNode("not in", left, self._parse_primary())
        return left

    def _parse_primary(self) -> ExprNode:
        tok = self._peek()
        if tok.kind == "LIT":
            self._consume()
            return LiteralNode(tok.value)
        if tok.kind == "(":
            self._consume()
            self._depth += 1
            if self._depth > MAX_EXPR_DEPTH:
                raise ExprError("Expression exceeds maximum nesting depth")
            try:
                inner = self._parse_or()
            finally:
                self._depth -= 1
            self._consume(")")
            return inner
        if tok.kind == "[":
            return self._parse_list()
        if tok.kind == "IDENT":
            parts = [str(self._consume("IDENT").value)]
            while self._peek().kind == ".":
                self._consume(".")
                parts.append(str(self._consume("IDENT").value))
            return PathNode(tuple(parts))
        raise ExprError(f"Unexpected token {tok.value!r} at pos {tok.pos}")

    def _parse_list(self) -> ListNode:
        self._consume("[")
        items: list[ExprNode] = []
        while self._peek().kind != "]":
            items.append(self._parse_primary())
            if self._peek().kind == ",":
                self._consume(",")
                if self._peek().kind == "]":
                    break
            else:
                break
        self._consume("]")
        return ListNode(tuple(items))


def compile_expr(source: str) -> ExprNode:
    """Parse and validate a safe policy expression into an immutable AST."""
    if not isinstance(source, str) or not source.strip():
        raise ExprError("Policy expression must be a non-empty string")
    return _Parser(_tokenize(source)).parse()


def eval_expr(source_or_node: str | ExprNode, env: Mapping[str, Any]) -> Any:
    """Evaluate a policy expression (string or compiled AST) against ``env``."""
    node = compile_expr(source_or_node) if isinstance(source_or_node, str) else source_or_node
    return node.eval(env)
