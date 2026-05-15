"""
Lexical Analyzer for Python Syntax Error Detection
Handles: Token generation, Symbol Table, Statement Transformation
"""
import re

# Python keywords
KEYWORDS = {
    'False', 'None', 'True', 'and', 'as', 'assert', 'async', 'await',
    'break', 'class', 'continue', 'def', 'del', 'elif', 'else', 'except',
    'finally', 'for', 'from', 'global', 'if', 'import', 'in', 'is',
    'lambda', 'nonlocal', 'not', 'or', 'pass', 'raise', 'return', 'try',
    'while', 'with', 'yield', 'print', 'input', 'range', 'int', 'float',
    'str', 'list', 'tuple', 'set', 'dict', 'len'
}

# Token patterns (order matters)
TOKEN_PATTERNS = [
    ('NEWLINE',      r'\n'),
    ('INDENT',       r'^[ \t]+'),
    ('FLOAT',        r'\d+\.\d*|\.\d+'),
    ('NUMBER',       r'\d+'),
    ('FSTRING',      r'f"[^"]*"|f\'[^\']*\''),
    ('STRING',       r'"[^"]*"|\'[^\']*\''),
    ('EQ_OP',        r'==|!=|<=|>='),
    ('AUG_ASSIGN',   r'\+=|-=|\*=|/=|//=|%=|\*\*='),
    ('ASSIGN',       r'='),
    ('ARITH_OP',     r'\*\*|//|[+\-*/%]'),
    ('RELOP',        r'[<>]'),
    ('LPAREN',       r'\('),
    ('RPAREN',       r'\)'),
    ('LBRACKET',     r'\['),
    ('RBRACKET',     r'\]'),
    ('LBRACE',       r'\{'),
    ('RBRACE',       r'\}'),
    ('COMMA',        r','),
    ('COLON',        r':'),
    ('DOT',          r'\.'),
    ('SEMICOLON',    r';'),
    ('IDENTIFIER',   r'[a-zA-Z_][a-zA-Z0-9_]*'),
    ('WHITESPACE',   r'[ \t]+'),
    ('UNKNOWN',      r'.'),
]

COMPILED = [(name, re.compile(pat)) for name, pat in TOKEN_PATTERNS]


class Token:
    def __init__(self, type_, value, line):
        self.type = type_
        self.value = value
        self.line = line

    def __repr__(self):
        return f"<{self.value!r}, {self.type}>"


class SymbolTable:
    def __init__(self):
        self.entries = {}  # name -> {line, scope, type}

    def add(self, name, line, scope='global', typ='unknown'):
        if name not in self.entries:
            self.entries[name] = {'line': line, 'scope': scope, 'type': typ}

    def display(self):
        rows = []
        rows.append(f"{'Variable':<20} {'Line':<8} {'Scope':<10} {'Type'}")
        rows.append('-' * 50)
        for name, info in self.entries.items():
            rows.append(f"{name:<20} {info['line']:<8} {info['scope']:<10} {info['type']}")
        return '\n'.join(rows)


class Lexer:
    def __init__(self, source_code):
        self.source = source_code
        self.tokens = []
        self.symbol_table = SymbolTable()
        self.errors = []
        self.transformed_statements = []

    def tokenize(self):
        lines = self.source.split('\n')
        for line_no, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            self._tokenize_line(line, line_no)
        return self.tokens

    def _tokenize_line(self, line, line_no):
        pos = 0
        line_tokens = []
        while pos < len(line):
            matched = False
            for name, pattern in COMPILED:
                m = pattern.match(line, pos)
                if m:
                    value = m.group(0)
                    if name not in ('WHITESPACE',):
                        tok = Token(name, value, line_no)
                        line_tokens.append(tok)
                        self.tokens.append(tok)
                        # Symbol table: track identifiers that are not keywords
                        if name == 'IDENTIFIER' and value not in KEYWORDS:
                            self.symbol_table.add(value, line_no)
                    pos = m.end()
                    matched = True
                    break
            if not matched:
                pos += 1

        # Build transformed statement for this line
        transformed = self._transform(line_tokens)
        if transformed:
            self.transformed_statements.append((line_no, transformed))

    def _transform(self, tokens):
        """Convert concrete values to abstract tokens for grammar matching."""
        result = []
        for tok in tokens:
            if tok.type == 'IDENTIFIER' and tok.value not in KEYWORDS:
                result.append('id')
            elif tok.type in ('NUMBER', 'FLOAT'):
                result.append('num')
            elif tok.type in ('STRING', 'FSTRING'):
                result.append('str')
            elif tok.type == 'ASSIGN':
                result.append('=')
            elif tok.type == 'ARITH_OP':
                result.append(tok.value)
            elif tok.type == 'EQ_OP':
                result.append(tok.value)
            elif tok.type == 'RELOP':
                result.append(tok.value)
            elif tok.type == 'AUG_ASSIGN':
                result.append(tok.value)
            elif tok.type in ('LPAREN', 'RPAREN', 'LBRACKET', 'RBRACKET',
                              'LBRACE', 'RBRACE', 'COMMA', 'COLON', 'NEWLINE'):
                result.append(tok.value)
            elif tok.type == 'IDENTIFIER' and tok.value in KEYWORDS:
                result.append(tok.value)
            else:
                result.append(tok.value)
        return ' '.join(result)

    def get_token_list(self):
        output = []
        for tok in self.tokens:
            if tok.type != 'NEWLINE':
                output.append(str(tok))
        return output