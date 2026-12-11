"""Core mini programming language: Lexer, Parser, AST, Visitor/Interpreter, and RuntimeEnvironment."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import time
from typing import Any, Callable

from patterns import (
    DispatchTable,
    log_activity,
    operation_counter,
    time_it,
)


# Lab 8 / Lab 9: Plain factorial function inspected by the Bytecode Inspector
def fact(n: int | float) -> int:
    """Compute iterative factorial of a non-negative integer."""
    if isinstance(n, bool) or not isinstance(n, (int, float)) or int(n) != n:
        raise ValueError(f"fact() requires an integer argument, got {n!r}")
    n_int = int(n)
    if n_int < 0:
        raise ValueError(f"fact() requires a non-negative integer, got {n_int}")
    res = 1
    for i in range(1, n_int + 1):
        res *= i
    return res


# ==========================================
# 1. TOKENS & LEXER (Lab 9: Mini Programming Language)
# ==========================================
class TokenType:
    """Token type constants recognized by Lexer and Parser."""

    NUMBER = "NUMBER"
    IDENTIFIER = "IDENTIFIER"
    PLUS = "+"
    MINUS = "-"
    MULTIPLY = "*"
    DIVIDE = "/"
    FLOOR_DIV = "//"
    MODULO = "%"
    POWER = "**"
    ASSIGN = "="
    LPAREN = "("
    RPAREN = ")"
    COMMA = ","
    SEMI = ";"
    NEWLINE = "NEWLINE"
    EOF = "EOF"


class Token:
    """Lexical token with type, value, and source position."""

    def __init__(self, type_: str, value: Any, line: int = 1, col: int = 1) -> None:
        self.type = type_
        self.value = value
        self.line = line
        self.col = col

    def __repr__(self) -> str:
        return f"Token({self.type}, {self.value!r})"


class Lexer:
    """Converts source text into a stream of Tokens (Lab 9: Lexer)."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0
        self.line = 1
        self.col = 1
        self.current_char: str | None = self.text[0] if self.text else None

    def advance(self) -> None:
        if self.current_char == "\n":
            self.line += 1
            self.col = 0
        self.pos += 1
        self.col += 1
        self.current_char = self.text[self.pos] if self.pos < len(self.text) else None

    def peek(self) -> str | None:
        next_pos = self.pos + 1
        return self.text[next_pos] if next_pos < len(self.text) else None

    def skip_horizontal_whitespace(self) -> None:
        while self.current_char is not None and self.current_char in (" ", "\t", "\r"):
            self.advance()

    def skip_comment(self) -> None:
        while self.current_char is not None and self.current_char != "\n":
            self.advance()

    def number(self) -> int | float:
        result = ""
        dot_seen = False
        while self.current_char is not None and (
            self.current_char.isdigit() or (self.current_char == "." and not dot_seen)
        ):
            if self.current_char == ".":
                dot_seen = True
            result += self.current_char
            self.advance()
        if result == ".":
            raise ValueError("Invalid numeric literal '.'")
        return float(result) if dot_seen else int(result)

    def identifier(self) -> str:
        result = ""
        while self.current_char is not None and (self.current_char.isalnum() or self.current_char == "_"):
            result += self.current_char
            self.advance()
        return result

    def get_next_token(self) -> Token:
        while self.current_char is not None:
            if self.current_char in (" ", "\t", "\r"):
                self.skip_horizontal_whitespace()
                continue
            if self.current_char == "#":
                self.skip_comment()
                continue
            if self.current_char == "\n":
                line, col = self.line, self.col
                self.advance()
                return Token(TokenType.NEWLINE, "\n", line, col)

            line, col = self.line, self.col

            if self.current_char.isalpha() or self.current_char == "_":
                return Token(TokenType.IDENTIFIER, self.identifier(), line, col)

            if self.current_char.isdigit() or (
                self.current_char == "." and (self.peek() or "").isdigit()
            ):
                return Token(TokenType.NUMBER, self.number(), line, col)

            if self.current_char == "=":
                self.advance()
                return Token(TokenType.ASSIGN, "=", line, col)

            if self.current_char == "+":
                self.advance()
                return Token(TokenType.PLUS, "+", line, col)

            if self.current_char == "-":
                self.advance()
                return Token(TokenType.MINUS, "-", line, col)

            if self.current_char == "*":
                self.advance()
                if self.current_char == "*":
                    self.advance()
                    return Token(TokenType.POWER, "**", line, col)
                return Token(TokenType.MULTIPLY, "*", line, col)

            if self.current_char == "/":
                self.advance()
                if self.current_char == "/":
                    self.advance()
                    return Token(TokenType.FLOOR_DIV, "//", line, col)
                return Token(TokenType.DIVIDE, "/", line, col)

            if self.current_char == "%":
                self.advance()
                return Token(TokenType.MODULO, "%", line, col)

            if self.current_char == "(":
                self.advance()
                return Token(TokenType.LPAREN, "(", line, col)

            if self.current_char == ")":
                self.advance()
                return Token(TokenType.RPAREN, ")", line, col)

            if self.current_char == ",":
                self.advance()
                return Token(TokenType.COMMA, ",", line, col)

            if self.current_char == ";":
                self.advance()
                return Token(TokenType.SEMI, ";", line, col)

            raise ValueError(f"Invalid character '{self.current_char}' at line {line}, col {col}")

        return Token(TokenType.EOF, None, self.line, self.col)

    def tokenize_all(self) -> list[Token]:
        """Collect all tokens (excluding EOF) for inspection."""
        tokens: list[Token] = []
        while True:
            tok = self.get_next_token()
            if tok.type == TokenType.EOF:
                break
            tokens.append(tok)
        return tokens


# ==========================================
# 2. AST NODES & PARSER
# ==========================================
class AST:
    """Base class for all Abstract Syntax Tree nodes."""


class Num(AST):
    def __init__(self, token: Token) -> None:
        self.token = token
        self.value = token.value

    def __repr__(self) -> str:
        return f"Num({self.value!r})"


class Var(AST):
    def __init__(self, token: Token) -> None:
        self.token = token
        self.name: str = token.value

    def __repr__(self) -> str:
        return f"Var({self.name!r})"


class UnaryOp(AST):
    def __init__(self, op: Token, operand: AST) -> None:
        self.token = self.op = op
        self.operand = operand

    def __repr__(self) -> str:
        return f"UnaryOp({self.op.value!r}, {self.operand!r})"


class BinOp(AST):
    def __init__(self, left: AST, op: Token, right: AST) -> None:
        self.left = left
        self.token = self.op = op
        self.right = right

    def __repr__(self) -> str:
        return f"BinOp({self.left!r}, {self.op.value!r}, {self.right!r})"


class Assign(AST):
    def __init__(self, left: Var, op: Token, right: AST) -> None:
        self.left = left
        self.token = self.op = op
        self.right = right

    def __repr__(self) -> str:
        return f"Assign({self.left.name!r}, {self.right!r})"


class Call(AST):
    def __init__(self, name_token: Token, args: list[AST]) -> None:
        self.token = name_token
        self.name: str = name_token.value
        self.args = args

    def __repr__(self) -> str:
        return f"Call({self.name!r}, {self.args!r})"


class Program(AST):
    def __init__(self, statements: list[AST]) -> None:
        self.statements = statements

    def __repr__(self) -> str:
        return f"Program({self.statements!r})"


def format_ast(node: AST, indent: int = 0) -> str:
    """Render an indented human-readable tree representation of an AST."""
    pad = "  " * indent
    if isinstance(node, Program):
        lines = [f"{pad}Program"]
        for stmt in node.statements:
            lines.append(format_ast(stmt, indent + 1))
        return "\n".join(lines)
    if isinstance(node, Assign):
        return "\n".join(
            [
                f"{pad}Assign(target={node.left.name})",
                format_ast(node.right, indent + 1),
            ]
        )
    if isinstance(node, BinOp):
        return "\n".join(
            [
                f"{pad}BinOp({node.op.value})",
                format_ast(node.left, indent + 1),
                format_ast(node.right, indent + 1),
            ]
        )
    if isinstance(node, UnaryOp):
        return "\n".join(
            [
                f"{pad}UnaryOp({node.op.value})",
                format_ast(node.operand, indent + 1),
            ]
        )
    if isinstance(node, Call):
        lines = [f"{pad}Call({node.name})"]
        for arg in node.args:
            lines.append(format_ast(arg, indent + 1))
        return "\n".join(lines)
    if isinstance(node, Var):
        return f"{pad}Var({node.name})"
    if isinstance(node, Num):
        return f"{pad}Num({node.value!r})"
    return f"{pad}{node!r}"


class Parser:
    """Recursive-descent parser producing an AST from a Lexer token stream (Lab 9: Parser)."""

    def __init__(self, lexer: Lexer) -> None:
        self.lexer = lexer
        self.tokens = self.lexer.tokenize_all()
        self.pos = 0
        self.current_token = self.tokens[0] if self.tokens else Token(TokenType.EOF, None)

    def error(self, message: str = "Invalid syntax") -> None:
        raise ValueError(
            f"{message} (near {self.current_token} at line {self.current_token.line}, col {self.current_token.col})"
        )

    def peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return Token(TokenType.EOF, None)

    def eat(self, token_type: str) -> None:
        if self.current_token.type == token_type:
            self.pos += 1
            self.current_token = self.tokens[self.pos] if self.pos < len(self.tokens) else Token(TokenType.EOF, None)
        else:
            self.error(f"Expected token {token_type}, got {self.current_token.type}")

    def _skip_separators(self) -> None:
        while self.current_token.type in (TokenType.NEWLINE, TokenType.SEMI):
            self.eat(self.current_token.type)

    def primary(self) -> AST:
        token = self.current_token
        if token.type == TokenType.NUMBER:
            self.eat(TokenType.NUMBER)
            return Num(token)
        if token.type == TokenType.IDENTIFIER:
            if self.peek().type == TokenType.LPAREN:
                self.eat(TokenType.IDENTIFIER)
                self.eat(TokenType.LPAREN)
                args: list[AST] = []
                if self.current_token.type != TokenType.RPAREN:
                    args.append(self.expr())
                    while self.current_token.type == TokenType.COMMA:
                        self.eat(TokenType.COMMA)
                        args.append(self.expr())
                self.eat(TokenType.RPAREN)
                return Call(token, args)
            self.eat(TokenType.IDENTIFIER)
            return Var(token)
        if token.type == TokenType.LPAREN:
            self.eat(TokenType.LPAREN)
            node = self.expr()
            self.eat(TokenType.RPAREN)
            return node
        self.error("Unexpected token in expression")

    def unary(self) -> AST:
        token = self.current_token
        if token.type in (TokenType.PLUS, TokenType.MINUS):
            self.eat(token.type)
            return UnaryOp(token, self.unary())
        return self.primary()

    def power(self) -> AST:
        node = self.unary()
        if self.current_token.type == TokenType.POWER:
            token = self.current_token
            self.eat(TokenType.POWER)
            node = BinOp(left=node, op=token, right=self.power())
        return node

    def term(self) -> AST:
        node = self.power()
        while self.current_token.type in (
            TokenType.MULTIPLY,
            TokenType.DIVIDE,
            TokenType.FLOOR_DIV,
            TokenType.MODULO,
        ):
            token = self.current_token
            self.eat(token.type)
            node = BinOp(left=node, op=token, right=self.power())
        return node

    def expr(self) -> AST:
        node = self.term()
        while self.current_token.type in (TokenType.PLUS, TokenType.MINUS):
            token = self.current_token
            self.eat(token.type)
            node = BinOp(left=node, op=token, right=self.term())
        return node

    def statement(self) -> AST:
        if self.current_token.type == TokenType.IDENTIFIER and self.peek().type == TokenType.ASSIGN:
            var_token = self.current_token
            self.eat(TokenType.IDENTIFIER)
            assign_token = self.current_token
            self.eat(TokenType.ASSIGN)
            rhs = self.statement() if (
                self.current_token.type == TokenType.IDENTIFIER and self.peek().type == TokenType.ASSIGN
            ) else self.expr()
            return Assign(left=Var(var_token), op=assign_token, right=rhs)
        return self.expr()

    def parse(self) -> Program:
        statements: list[AST] = []
        self._skip_separators()
        while self.current_token.type != TokenType.EOF:
            statements.append(self.statement())
            if self.current_token.type in (TokenType.NEWLINE, TokenType.SEMI):
                self._skip_separators()
            elif self.current_token.type != TokenType.EOF:
                self.error("Expected newline, ';', or end of input")
        if not statements:
            raise ValueError("Empty input: nothing to parse.")
        return Program(statements)


# ==========================================
# 3. EVALUATOR (Lab 8: Visitor Pattern)
# ==========================================
class NodeVisitor:
    """Dispatches AST nodes to `visit_<NodeType>` methods dynamically (Lab 8)."""

    def visit(self, node: AST) -> Any:
        method_name = f"visit_{type(node).__name__}"
        visitor = getattr(self, method_name, self.generic_visit)
        return visitor(node)

    def generic_visit(self, node: AST) -> Any:
        raise NotImplementedError(f"No visit_{type(node).__name__} method defined.")


_BIN_OPS: dict[str, Callable[[Any, Any], Any]] = {
    TokenType.PLUS: lambda a, b: a + b,
    TokenType.MINUS: lambda a, b: a - b,
    TokenType.MULTIPLY: lambda a, b: a * b,
    TokenType.DIVIDE: lambda a, b: a / b,
    TokenType.FLOOR_DIV: lambda a, b: a // b,
    TokenType.MODULO: lambda a, b: a % b,
    TokenType.POWER: lambda a, b: a ** b,
}


class Interpreter(NodeVisitor):
    """Evaluates parsed AST nodes within a RuntimeEnvironment."""

    def __init__(self, runtime_env: RuntimeEnvironment) -> None:
        self.env = runtime_env
        self.statement_trace: list[tuple[str, Any]] = []

    def visit_Program(self, node: Program) -> Any:
        result: Any = None
        for stmt in node.statements:
            result = self.visit(stmt)
            label = f"{stmt.left.name} =" if isinstance(stmt, Assign) else "expr"
            self.statement_trace.append((label, result))
        return result

    def visit_BinOp(self, node: BinOp) -> Any:
        op_fn = _BIN_OPS.get(node.op.type)
        if op_fn is None:
            raise ValueError(f"Unsupported binary operator: {node.op.value}")
        left_val = self.visit(node.left)
        right_val = self.visit(node.right)
        if node.op.type in (TokenType.DIVIDE, TokenType.FLOOR_DIV, TokenType.MODULO) and right_val == 0:
            raise ZeroDivisionError("Division by zero is not allowed.")
        return op_fn(left_val, right_val)

    def visit_UnaryOp(self, node: UnaryOp) -> Any:
        val = self.visit(node.operand)
        if node.op.type == TokenType.PLUS:
            return +val
        if node.op.type == TokenType.MINUS:
            return -val
        raise ValueError(f"Unsupported unary operator: {node.op.value}")

    def visit_Num(self, node: Num) -> int | float:
        return node.value

    def visit_Var(self, node: Var) -> Any:
        if not self.env.has_var(node.name):
            raise NameError(f"Name '{node.name}' is not defined")
        return self.env.get(node.name)

    def visit_Assign(self, node: Assign) -> Any:
        val = self.visit(node.right)
        self.env.set(node.left.name, val)
        return val

    def visit_Call(self, node: Call) -> Any:
        if not self.env.dispatch.has(node.name):
            raise NameError(f"Function '{node.name}' is not defined")
        evaluated_args = [self.visit(arg) for arg in node.args]
        return self.env.dispatch.dispatch(node.name, *evaluated_args)


# ==========================================
# 4. RUNTIME ENVIRONMENT
# ==========================================
@dataclass
class ExecutionResult:
    """Rich execution output used by GUI, history, and reporting."""

    source: str
    value: Any
    ast_tree: Program
    ast_text: str
    tokens: list[Token]
    statement_trace: list[tuple[str, Any]]
    elapsed_seconds: float
    execution_number: int
    timestamp: float = field(default_factory=time.time)

    @property
    def elapsed_ms(self) -> float:
        return self.elapsed_seconds * 1000.0


class RuntimeEnvironment:
    """Holds variable bindings, dynamic function dispatch, closure counter, and execution history (Lab 9)."""

    def __init__(self) -> None:
        self.storage: dict[str, Any] = {
            "pi": math.pi,
            "e": math.e,
        }
        self.dispatch = DispatchTable()
        self.increment_op, self.get_op_count = operation_counter(0)
        self.history: list[ExecutionResult] = []
        self._register_builtin_functions()

    def _register_builtin_functions(self) -> None:
        builtins: dict[str, tuple[Callable[..., Any], str]] = {
            "fact": (fact, "Iterative factorial of a non-negative integer"),
            "sqrt": (math.sqrt, "Square root"),
            "sin": (math.sin, "Sine (radians)"),
            "cos": (math.cos, "Cosine (radians)"),
            "tan": (math.tan, "Tangent (radians)"),
            "log": (math.log, "Natural logarithm (or base as 2nd arg)"),
            "log10": (math.log10, "Base-10 logarithm"),
            "exp": (math.exp, "Exponential e**x"),
            "abs": (abs, "Absolute value"),
            "round": (round, "Round number"),
            "pow": (pow, "Power x**y"),
            "min": (min, "Minimum of arguments"),
            "max": (max, "Maximum of arguments"),
        }
        for name, (fn, desc) in builtins.items():
            self.dispatch.register(name, fn, desc)

    def register_function(self, name: str, func: Callable[..., Any], description: str = "") -> None:
        self.dispatch.register(name, func, description)

    def unregister_function(self, name: str) -> bool:
        return self.dispatch.unregister(name)

    def set(self, name: str, value: Any) -> None:
        self.storage[name] = value

    def get(self, name: str) -> Any:
        return self.storage.get(name, None)

    def has_var(self, name: str) -> bool:
        return name in self.storage

    def clear_variables(self, keep_constants: bool = True) -> None:
        self.storage.clear()
        if keep_constants:
            self.storage["pi"] = math.pi
            self.storage["e"] = math.e

    def get_state(self) -> dict[str, Any]:
        return dict(self.storage)

    def restore_state(self, state: dict[str, Any]) -> None:
        self.storage = dict(state)

    @log_activity
    @time_it
    def execute(self, code_str: str) -> Any:
        """Execute code string (single or multi-line) and return the final result."""
        return self._run_program(code_str).value

    def execute_detailed(self, code_str: str) -> ExecutionResult:
        """Execute code string via `execute()` and return the full ExecutionResult."""
        self.execute(code_str)
        return self.history[-1]

    def _run_program(self, code_str: str) -> ExecutionResult:
        start = time.perf_counter()
        lexer = Lexer(code_str)
        tokens = lexer.tokenize_all()
        parser = Parser(Lexer(code_str))
        tree = parser.parse()
        interpreter = Interpreter(self)
        value = interpreter.visit(tree)
        elapsed_seconds = time.perf_counter() - start
        exec_num = self.increment_op(1)
        result = ExecutionResult(
            source=code_str,
            value=value,
            ast_tree=tree,
            ast_text=format_ast(tree),
            tokens=tokens,
            statement_trace=interpreter.statement_trace,
            elapsed_seconds=elapsed_seconds,
            execution_number=exec_num,
        )
        self.history.append(result)
        return result
