"""Safe expression evaluator for policy pack expressions.

Replaces eval() with a simple recursive descent parser for the expression language:
- comparisons (==, !=, <, <=, >, >=)
- boolean operators (and, or, not)
- dotted path access (state.verified, flags.dnc, crm.emi_amount)
- membership test (in)
- literals (strings, numbers, true, false, null)
"""

from __future__ import annotations

from typing import Any


class ExprParser:
    """Simple recursive descent parser for policy expressions."""

    def __init__(self, expr: str) -> None:
        self.expr = expr
        self.pos = 0
        self.tokens = self._tokenize(expr)

    def _tokenize(self, expr: str) -> list[str]:
        """Tokenize the expression string."""
        tokens = []
        i = 0
        while i < len(expr):
            if expr[i].isspace():
                i += 1
                continue
            if expr[i] in "()[]{}.,":
                tokens.append(expr[i])
                i += 1
                continue
            if expr[i] in "+-*/%<>=!":
                # Check for multi-char operators
                two_char = expr[i : i + 2]
                if two_char in ("==", "!=", "<=", ">="):
                    tokens.append(two_char)
                    i += 2
                    continue
                if i + 1 < len(expr) and expr[i : i + 2] in ("==", "!=", "<=", ">="):
                    tokens.append(expr[i : i + 2])
                    i += 2
                    continue
                tokens.append(expr[i])
                i += 1
                continue
            # Identifier or literal
            start = i
            while i < len(expr) and (expr[i].isalnum() or expr[i] in "_."):
                i += 1
            tokens.append(expr[start:i])
        return tokens

    def parse(self) -> ExprNode:
        """Parse the expression and return an AST node."""
        self.pos = 0
        return self._parse_or()

    def _peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _consume(self, expected: str | None = None) -> str:
        tok = self._peek()
        if tok is None:
            raise ValueError("Unexpected end of expression")
        if expected and tok != expected:
            raise ValueError(f"Expected {expected}, got {tok}")
        self.pos += 1
        return tok

    def _parse_or(self) -> ExprNode:
        left = self._parse_and()
        while self._peek() == "or":
            self._consume("or")
            right = self._parse_and()
            left = OrExpr(left, right)
        return left

    def _parse_and(self) -> ExprNode:
        left = self._parse_not()
        while self._peek() == "and":
            self._consume("and")
            right = self._parse_not()
            left = AndExpr(left, right)
        return left

    def _parse_not(self) -> ExprNode:
        if self._peek() == "not":
            self._consume("not")
            return NotExpr(self._parse_not())
        return self._parse_comparison()

    def _parse_comparison(self) -> ExprNode:
        left = self._parse_in()
        while True:
            tok = self._peek()
            if tok in ("==", "!=", "<", "<=", ">", ">="):
                self._consume()
                right = self._parse_in()
                left = CompareExpr(left, tok, right)
            else:
                break
        return left

    def _parse_in(self) -> ExprNode:
        left = self._parse_primary()
        if self._peek() == "in":
            self._consume("in")
            right = self._parse_primary()
            return InExpr(left, right)
        return left

    def _parse_primary(self) -> ExprNode:
        tok = self._peek()
        if tok is None:
            raise ValueError("Unexpected end of expression")
        if tok == "(":
            self._consume("(")
            node = self._parse_or()
            self._consume(")")
            return node
        if tok == "true":
            self._consume("true")
            return LiteralExpr(True)
        if tok == "false":
            self._consume("false")
            return LiteralExpr(False)
        if tok == "null":
            self._consume("null")
            return LiteralExpr(None)
        # Number literal
        try:
            val = float(tok)
            self._consume()
            return LiteralExpr(val)
        except ValueError:
            pass
        # String literal (quoted)
        if tok.startswith('"') and tok.endswith('"'):
            self._consume()
            return LiteralExpr(tok[1:-1])
        if tok.startswith("'") and tok.endswith("'"):
            self._consume()
            return LiteralExpr(tok[1:-1])
        # Dotted path or identifier
        return self._parse_dotted_path()

    def _parse_dotted_path(self) -> ExprNode:
        parts = []
        while True:
            tok = self._peek()
            if tok is None or not (tok.isidentifier() or tok.isdigit()):
                break
            parts.append(tok)
            self._consume()
            if self._peek() == ".":
                self._consume(".")
            else:
                break
        if not parts:
            raise ValueError("Expected identifier")
        return PathExpr(parts)


class ExprNode:
    """Base class for expression AST nodes."""

    def evaluate(self, env: dict[str, Any]) -> Any:
        raise NotImplementedError


class LiteralExpr(ExprNode):
    def __init__(self, value: Any) -> None:
        self.value = value

    def evaluate(self, env: dict[str, Any]) -> Any:
        return self.value


class PathExpr(ExprNode):
    def __init__(self, parts: list[str]) -> None:
        self.parts = parts

    def evaluate(self, env: dict[str, Any]) -> Any:
        current: Any = env
        for part in self.parts:
            if isinstance(current, dict):
                current = current.get(part)
            elif hasattr(current, part):
                current = getattr(current, part)
            else:
                return None
            if current is None:
                return None
        return current


class CompareExpr(ExprNode):
    def __init__(self, left: ExprNode, op: str, right: ExprNode) -> None:
        self.left = left
        self.op = op
        self.right = right

    def evaluate(self, env: dict[str, Any]) -> bool:
        lval = self.left.evaluate(env)
        rval = self.right.evaluate(env)
        if lval is None or rval is None:
            return False
        if self.op == "==":
            return bool(lval == rval)
        if self.op == "!=":
            return bool(lval != rval)
        if self.op == "<":
            return bool(lval < rval)
        if self.op == "<=":
            return bool(lval <= rval)
        if self.op == ">":
            return bool(lval > rval)
        if self.op == ">=":
            return bool(lval >= rval)
        return False


class InExpr(ExprNode):
    def __init__(self, left: ExprNode, right: ExprNode) -> None:
        self.left = left
        self.right = right

    def evaluate(self, env: dict[str, Any]) -> bool:
        lval = self.left.evaluate(env)
        rval = self.right.evaluate(env)
        if rval is None:
            return False
        try:
            return lval in rval
        except Exception:
            return False


class AndExpr(ExprNode):
    def __init__(self, left: ExprNode, right: ExprNode) -> None:
        self.left = left
        self.right = right

    def evaluate(self, env: dict[str, Any]) -> bool:
        return bool(self.left.evaluate(env)) and bool(self.right.evaluate(env))


class OrExpr(ExprNode):
    def __init__(self, left: ExprNode, right: ExprNode) -> None:
        self.left = left
        self.right = right

    def evaluate(self, env: dict[str, Any]) -> bool:
        return bool(self.left.evaluate(env)) or bool(self.right.evaluate(env))


class NotExpr(ExprNode):
    def __init__(self, operand: ExprNode) -> None:
        self.operand = operand

    def evaluate(self, env: dict[str, Any]) -> bool:
        return not bool(self.operand.evaluate(env))


def eval_expr(expr: str | None, env: dict[str, Any]) -> bool:
    """Safely evaluate a policy expression without using eval()."""
    if expr is None:
        return True
    try:
        parser = ExprParser(expr)
        ast = parser.parse()
        return bool(ast.evaluate(env))
    except Exception:
        return False
