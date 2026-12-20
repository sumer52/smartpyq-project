"""Exact, bounded arithmetic for explicit calculator-style chat requests.

Only a tiny AST whitelist is interpreted; no eval, names, calls or arbitrary code.
University-level symbolic, proof and word problems remain with the AI tutor.
"""
import ast
from fractions import Fraction
import re


def exact_arithmetic(prompt: str) -> str | None:
    """Solve a standalone arithmetic expression, or return None if unsupported."""
    expression = prompt.strip()
    expression = re.sub(r"^(?:calculate|evaluate|compute|simplify|what is)\s+", "", expression, flags=re.I)
    expression = expression.rstrip("?=").strip().replace("×", "*").replace("÷", "/").replace("−", "-")
    if len(expression) > 100 or not re.fullmatch(r"[0-9.()+*/^\-\s]+", expression):
        return None
    if not re.search(r"[+*/^\-]", expression):
        return None
    expression = expression.replace("^", "**")
    steps: list[str] = []

    def bounded(value: Fraction) -> Fraction:
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > 512:
            raise ValueError("Result too large")
        return value

    def visit(node: ast.AST) -> Fraction:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            # Use the original decimal text, never the binary float representation.
            return bounded(Fraction(ast.get_source_segment(expression, node)))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if not isinstance(node, ast.BinOp):
            raise ValueError("Unsupported expression")
        a, b = visit(node.left), visit(node.right)
        if isinstance(node.op, ast.Add):
            symbol, result = "+", a + b
        elif isinstance(node.op, ast.Sub):
            symbol, result = "-", a - b
        elif isinstance(node.op, ast.Mult):
            symbol, result = "×", a * b
        elif isinstance(node.op, ast.Div):
            symbol, result = "÷", a / b
        elif isinstance(node.op, ast.Pow) and b.denominator == 1 and abs(b) <= 20:
            symbol, result = "^", a ** int(b)
        else:
            raise ValueError("Unsupported operator")
        result = bounded(result)
        steps.append(f"{a} {symbol} ({b}) = {result}")
        return result

    try:
        parsed = ast.parse(expression, mode="eval")
        if sum(1 for _ in ast.walk(parsed)) > 60:
            return None
        result = visit(parsed.body)
    except (ValueError, SyntaxError, TypeError, ZeroDivisionError, OverflowError, RecursionError):
        return None
    if not steps:
        return None
    return "### Exact calculation\n\n" + "\n".join(f"{n}. {step}" for n, step in enumerate(steps, 1)) + f"\n\n**Final answer: {result}**"
