import re

class ExpressionInterpreter:
    def __init__(self, expression: str):
        # Tokenize numbers, operators, and parentheses using regex
        self.tokens = re.findall(r'\d+(?:\.\d+)?|\+|\-|\*|/|\(|\)', expression)
        self.pos = 0

    def current_token(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def eat(self, token):
        if self.current_token() == token:
            self.pos += 1
        else:
            raise ValueError(f"Expected '{token}', got '{self.current_token()}'")

    def factor(self):
        token = self.current_token()
        if token is None:
            raise ValueError("Unexpected end of expression")
        
        # Handle parenthesized sub-expressions
        if token == '(':
            self.pos += 1
            result = self.expr()
            self.eat(')')
            return result
        
        # Handle integers and floating-point numbers
        try:
            self.pos += 1
            return float(token) if '.' in token else int(token)
        except ValueError:
            raise ValueError(f"Unexpected token '{token}'")

    def term(self):
        result = self.factor()
        while self.current_token() in ('*', '/'):
            op = self.current_token()
            self.pos += 1
            if op == '*':
                result *= self.factor()
            elif op == '/':
                result /= self.factor()
        return result

    def expr(self):
        result = self.term()
        while self.current_token() in ('+', '-'):
            op = self.current_token()
            self.pos += 1
            if op == '+':
                result += self.term()
            elif op == '-':
                result -= self.term()
        return result

    def evaluate(self):
        result = self.expr()
        if self.current_token() is not None:
            raise ValueError(f"Unexpected trailing tokens: {self.tokens[self.pos:]}")
        return result

# --- Usage Example ---
expr_str = "3 + 5 * (10 - 4) / 2"
interpreter = ExpressionInterpreter(expr_str)
print(f"Expression: {expr_str}")
print(f"Result: {interpreter.evaluate()}")  # Output: 18.0