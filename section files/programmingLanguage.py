import re

# ==========================================
# 1. TOKENS (Lexer)
# ==========================================
class TokenType:
    NUMBER = 'NUMBER'
    IDENTIFIER = 'IDENTIFIER'
    PLUS = '+'
    MINUS = '-'
    MULTIPLY = '*'
    DIVIDE = '/'
    ASSIGN = '='
    LPAREN = '('
    RPAREN = ')'
    EOF = 'EOF'

class Token:
    def __init__(self, type_, value):
        self.type = type_
        self.value = value

    def __repr__(self):
        return f"Token({self.type}, {repr(self.value)})"

class Lexer:
    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.current_char = self.text[self.pos] if self.text else None

    def advance(self):
        self.pos += 1
        if self.pos < len(self.text):
            self.current_char = self.text[self.pos]
        else:
            self.current_char = None

    def skip_whitespace(self):
        while self.current_char is not None and self.current_char.isspace():
            self.advance()

    def number(self):
        result = ''
        while self.current_char is not None and (self.current_char.isdigit() or self.current_char == '.'):
            result += self.current_char
            self.advance()
        return float(result) if '.' in result else int(result)

    def identifier(self):
        result = ''
        while self.current_char is not None and (self.current_char.isalnum() or self.current_char == '_'):
            result += self.current_char
            self.advance()
        return result

    def get_next_token(self):
        while self.current_char is not None:
            if self.current_char.isspace():
                self.skip_whitespace()
                continue
            if self.current_char.isalpha() or self.current_char == '_':
                return Token(TokenType.IDENTIFIER, self.identifier())
            if self.current_char.isdigit():
                return Token(TokenType.NUMBER, self.number())
            if self.current_char == '=':
                self.advance()
                return Token(TokenType.ASSIGN, '=')
            if self.current_char == '+':
                self.advance()
                return Token(TokenType.PLUS, '+')
            if self.current_char == '-':
                self.advance()
                return Token(TokenType.MINUS, '-')
            if self.current_char == '*':
                self.advance()
                return Token(TokenType.MULTIPLY, '*')
            if self.current_char == '/':
                self.advance()
                return Token(TokenType.DIVIDE, '/')
            if self.current_char == '(':
                self.advance()
                return Token(TokenType.LPAREN, '(')
            if self.current_char == ')':
                self.advance()
                return Token(TokenType.RPAREN, ')')
            raise ValueError(f"Invalid character: '{self.current_char}'")
        return Token(TokenType.EOF, None)

# ==========================================
# 2. PARSER (Abstract Syntax Tree Nodes)
# ==========================================
class AST: pass

class Num(AST):
    def __init__(self, token):
        self.token = token
        self.value = token.value

class Var(AST):
    def __init__(self, token):
        self.token = token
        self.name = token.value

class BinOp(AST):
    def __init__(self, left, op, right):
        self.left = left
        self.token = self.op = op
        self.right = right

class Assign(AST):
    def __init__(self, left, op, right):
        self.left = left
        self.token = self.op = op
        self.right = right

class Parser:
    def __init__(self, lexer):
        self.lexer = lexer
        self.current_token = self.lexer.get_next_token()

    def error(self, message="Invalid syntax"):
        raise ValueError(message)

    def eat(self, token_type):
        if self.current_token.type == token_type:
            self.current_token = self.lexer.get_next_token()
        else:
            self.error(f"Expected token {token_type}, got {self.current_token.type}")

    def factor(self):
        token = self.current_token
        if token.type == TokenType.NUMBER:
            self.eat(TokenType.NUMBER)
            return Num(token)
        elif token.type == TokenType.IDENTIFIER:
            self.eat(TokenType.IDENTIFIER)
            return Var(token)
        elif token.type == TokenType.LPAREN:
            self.eat(TokenType.LPAREN)
            node = self.expr()
            self.eat(TokenType.RPAREN)
            return node
        self.error()

    def term(self):
        node = self.factor()
        while self.current_token.type in (TokenType.MULTIPLY, TokenType.DIVIDE):
            token = self.current_token
            if token.type == TokenType.MULTIPLY:
                self.eat(TokenType.MULTIPLY)
            elif token.type == TokenType.DIVIDE:
                self.eat(TokenType.DIVIDE)
            node = BinOp(left=node, op=token, right=self.factor())
        return node

    def expr(self):
        node = self.term()
        while self.current_token.type in (TokenType.PLUS, TokenType.MINUS):
            token = self.current_token
            if token.type == TokenType.PLUS:
                self.eat(TokenType.PLUS)
            elif token.type == TokenType.MINUS:
                self.eat(TokenType.MINUS)
            node = BinOp(left=node, op=token, right=self.term())
        return node

    def assignment(self):
        node = self.factor()
        if self.current_token.type == TokenType.ASSIGN:
            token = self.current_token
            self.eat(TokenType.ASSIGN)
            node = Assign(left=node, op=token, right=self.expr())
        return node

    def parse(self):
        return self.assignment()

# ==========================================
# 3. EVALUATOR (Visitor Pattern)
# ==========================================
class NodeVisitor:
    def visit(self, node):
        method_name = f'visit_{type(node).__name__}'
        visitor = getattr(self, method_name, self.generic_visit)
        return visitor(node)

    def generic_visit(self, node):
        raise NotImplementedError(f'No visit_{type(node).__name__} method defined.')

class Interpreter(NodeVisitor):
    def __init__(self, runtime_env):
        self.env = runtime_env

    def visit_BinOp(self, node):
        if node.op.type == TokenType.PLUS:
            return self.visit(node.left) + self.visit(node.right)
        elif node.op.type == TokenType.MINUS:
            return self.visit(node.left) - self.visit(node.right)
        elif node.op.type == TokenType.MULTIPLY:
            return self.visit(node.left) * self.visit(node.right)
        elif node.op.type == TokenType.DIVIDE:
            return self.visit(node.left) / self.visit(node.right)

    def visit_Num(self, node):
        return node.value

    def visit_Var(self, node):
        var_name = node.name
        val = self.env.get(var_name)
        if val is None:
            raise NameError(f"Name '{var_name}' is not defined")
        return val

    def visit_Assign(self, node):
        var_name = node.left.name
        val = self.visit(node.right)
        self.env.set(var_name, val)
        return val

# ==========================================
# 4. BASIC RUNTIME (State / Environment)
# ==========================================
class RuntimeEnvironment:
    def __init__(self):
        self.storage = {}

    def set(self, name, value):
        self.storage[name] = value

    def get(self, name):
        return self.storage.get(name, None)

    def execute(self, code_str):
        lexer = Lexer(code_str)
        parser = Parser(lexer)
        tree = parser.parse()
        interpreter = Interpreter(self)
        return interpreter.visit(tree)

# --- Usage Example ---
runtime = RuntimeEnvironment()
print("x = 10 ->", runtime.execute("x = 10"))
print("y = x + 5 ->", runtime.execute("y = x + 5"))
print("y = y * 2 ->", runtime.execute("y = y * 2"))