import ast
import math
import operator
from collections.abc import Callable

from pydantic import BaseModel, Field

from agent.tools.tool import Tool

MAX_EXPONENT = 1000

BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
}

FUNCTIONS: dict[str, Callable[..., float]] = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "ceil": math.ceil,
    "floor": math.floor,
    "pow": math.pow,
}


class CalculatorArgs(BaseModel):
    expression: str = Field(
        description=(
            "Mathematical expression to evaluate, e.g. '(12 + 8) * 3 / 4', "
            "'2 ** 10', or 'sqrt(144)'"
        )
    )


def _eval_node(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        raise ValueError(f"Unsupported constant: {node.value!r}")

    if isinstance(node, ast.Name):
        if node.id in CONSTANTS:
            return CONSTANTS[node.id]
        raise ValueError(f"Unknown identifier: {node.id}")

    if isinstance(node, ast.UnaryOp):
        op = UNARY_OPS.get(type(node.op))
        if op is None:
            raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
        return op(_eval_node(node.operand))

    if isinstance(node, ast.BinOp):
        op = BINARY_OPS.get(type(node.op))
        if op is None:
            raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise ValueError(f"Exponent too large (max {MAX_EXPONENT})")
        return op(left, right)

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.keywords:
            raise ValueError("Only simple math function calls are supported")
        func = FUNCTIONS.get(node.func.id)
        if func is None:
            raise ValueError(f"Unknown function: {node.func.id}")
        args = [_eval_node(arg) for arg in node.args]
        if node.func.id == "pow" and len(args) >= 2 and abs(args[1]) > MAX_EXPONENT:
            raise ValueError(f"Exponent too large (max {MAX_EXPONENT})")
        return func(*args)

    raise ValueError(f"Unsupported expression syntax: {type(node).__name__}")


def _format_number(value: int | float) -> str:
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError("Result is not a finite number")
        if value.is_integer():
            return str(int(value))
        return str(round(value, 12))
    return str(value)


def calculate(args: CalculatorArgs) -> str:
    """Safely evaluate a mathematical expression without using raw eval()."""
    expr = args.expression.strip()
    if not expr:
        return "Please provide a mathematical expression."

    try:
        tree = ast.parse(expr, mode="eval")
        result = _eval_node(tree)
        return _format_number(result)
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError, TypeError) as error:
        return f"Could not evaluate '{expr}': {error}"


calculator_tool = Tool(
    name="calculator",
    description=(
        "Evaluate a mathematical expression safely (supports +, -, *, /, //, %, **, "
        "parentheses, pi, e, and functions like sqrt, sin, cos, tan, log, round, abs, min, max)"
    ),
    args=CalculatorArgs,
    execute=calculate,
)
