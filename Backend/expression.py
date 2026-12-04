"""
Simple maths in number inputs, e.g. -5-2, 40/2 or 3*(2+1.5). Only numbers, + - * /, brackets and pi: the text is
read as a Python expression tree and only those parts are calculated, nothing else is ever run.
"""
import ast
import math
import operator

ALLOWED_CHARACTERS = "0123456789.,+-*/() pi" # for the input validator
_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_NAMES = {"pi": math.pi}


def evaluate(text):
    """The value of a number or a simple calculation, None if the text is incomplete or not one (e.g. "", "-", "4/")."""
    text = str(text).strip().replace(",", ".") # a decimal comma like 1,5
    if not text:
        return None
    try:
        value = _value(ast.parse(text, mode="eval").body)
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError, RecursionError):
        return None
    return value if math.isfinite(value) else None


def is_calculation(text):
    # True for a calculation that evaluate() can work out, False for a plain number (it stays as it was typed)
    try:
        float(str(text).strip())
        return False
    except ValueError:
        return evaluate(text) is not None


def _value(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in _NAMES:
        return _NAMES[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        return _BINARY[type(node.op)](_value(node.left), _value(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_value(node.operand))
    raise ValueError("not a simple calculation")
