"""Safe arithmetic in Python.

The LLM never does arithmetic itself. It only writes an expression such as
"40 + 2.1 * 70 - 1.5 * 5" (numbers taken from the book's formula), and this
module calculates it. We parse the expression with `ast` and allow only
numbers, + - * / ** and a few math functions, so no other code can run.
"""
import ast
import math
import operator

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCTIONS = {
    "exp": math.exp,
    "log": math.log,      # natural log; log(x, base) also works
    "log2": math.log2,
    "log10": math.log10,
    "sqrt": math.sqrt,
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
}
_CONSTANTS = {"e": math.e, "pi": math.pi}


class CalculationError(ValueError):
    pass


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Name) and node.id in _CONSTANTS:
        return _CONSTANTS[node.id]
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in _FUNCTIONS and not node.keywords):
        return _FUNCTIONS[node.func.id](*[_eval(a) for a in node.args])
    raise CalculationError(f"Not allowed in a calculation: {ast.dump(node)[:60]}")


def calculate(expression: str) -> float:
    """Evaluate a plain arithmetic expression safely and return the number."""
    text = (expression.replace("×", "*").replace("·", "*").replace("−", "-")
            .replace("÷", "/").replace("^", "**"))
    try:
        tree = ast.parse(text, mode="eval")
        value = _eval(tree)
    except CalculationError:
        raise
    except Exception as exc:  # syntax error, division by zero, overflow ...
        raise CalculationError(f"Could not calculate '{expression}': {exc}") from exc
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise CalculationError(f"Result of '{expression}' is not a finite number")
    return value


def format_number(value: float) -> str:
    """Show a number in a readable way: 179.5 -> '179.5', 0.7310585 -> '0.7311'."""
    if float(value).is_integer():
        return f"{int(value):,}"
    if abs(value) >= 100:
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    return f"{value:.4g}"
