"""
Syntax Error Checker
Validates: variable names, operators, indentation, brackets/quotes,
           conditionals, print, input, loops
"""
import re
from lexer import KEYWORDS, Token


class SyntaxChecker:
    def __init__(self, source_code, tokens):
        self.source = source_code
        self.lines = source_code.split('\n')
        self.tokens = tokens
        self.errors = []
        self.warnings = []

    # ─────────────────────────────────────────────
    # 3.1  Variable Name Validation
    # ─────────────────────────────────────────────
    def check_variable_names(self):
        for i, line in enumerate(self.lines, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            # Rule 1: starts with digit  e.g.  2var = 5
            m = re.match(r'^(\d+[a-zA-Z_]\w*)\s*=', stripped)
            if m:
                self.errors.append((i, f"Invalid variable name '{m.group(1)}': cannot start with a digit."))
            # Rule 2: keyword used as variable  e.g.  if = 10
            m2 = re.match(r'^(\w+)\s*=', stripped)
            if m2 and m2.group(1) in KEYWORDS:
                self.errors.append((i, f"'{m2.group(1)}' is a keyword and cannot be used as a variable name."))
            # Rule 3: literal on LHS  e.g.  5 = a
            m3 = re.match(r'^(\d+[\.\d]*)\s*=\s*', stripped)
            if m3 and not re.match(r'^.*==', stripped):
                self.errors.append((i, f"Literal '{m3.group(1)}' cannot appear on left-hand side of assignment."))

    # ─────────────────────────────────────────────
    # 4.   Operator Validation
    # ─────────────────────────────────────────────
    def check_operators(self):
        invalid_ops = re.compile(r'(?<![=<>!])={2,}(?!=)|[&|]{1}(?![&|])')
        for i, line in enumerate(self.lines, 1):
            stripped = line.strip()
            if stripped.startswith('#'):
                continue
            # Detect consecutive operators like  a ** ** b  or  a +* b
            m = re.search(r'([+\-*/%]{2,})', stripped)
            if m:
                op = m.group(1)
                # Allow ** and // and unary +/- after operator
                if op not in ('**', '//') and not re.match(r'^[+\-]{1}$', op):
                    self.errors.append((i, f"Invalid operator sequence '{op}'."))

    # ─────────────────────────────────────────────
    # 5.   Indentation Error Detection
    # ─────────────────────────────────────────────
    def check_indentation(self):
        expect_indent = False
        prev_indent = 0
        indent_char = None  # 'space' or 'tab'

        for i, line in enumerate(self.lines, 1):
            if not line.strip():
                continue
            raw_indent = len(line) - len(line.lstrip())
            leading = line[:raw_indent]

            # Rule 4: detect mixed indentation
            if leading:
                has_space = ' ' in leading
                has_tab   = '\t' in leading
                if has_space and has_tab:
                    self.errors.append((i, "Mixed spaces and tabs in indentation."))
                elif indent_char is None:
                    indent_char = 'tab' if has_tab else 'space'
                elif has_tab and indent_char == 'space':
                    self.errors.append((i, "Inconsistent indentation: expected spaces, found tab."))
                elif has_space and indent_char == 'tab':
                    self.errors.append((i, "Inconsistent indentation: expected tabs, found space."))

            stripped = line.strip()

            # Rule 3: colon not at end of block statement
            if stripped.endswith(':'):
                if re.match(r'^(if|elif|else|for|while|def|class|try|except|finally|with)\b', stripped):
                    expect_indent = True
                else:
                    self.errors.append((i, f"Unexpected colon at end of line: '{stripped}'."))

            elif expect_indent:
                # Rule 1: block header must be followed by indented line
                if raw_indent <= prev_indent:
                    self.errors.append((i, f"Expected indented block after colon but found no indentation."))
                expect_indent = False

            else:
                # Rule 2: unexpected extra indentation
                if raw_indent > prev_indent and not expect_indent:
                    self.errors.append((i, f"Unexpected indentation at line {i}."))

            if stripped:
                prev_indent = raw_indent

    # ─────────────────────────────────────────────
    # 6.   Bracket and Quote Matching
    # ─────────────────────────────────────────────
    def check_brackets_quotes(self):
        stack = []
        matching = {')': '(', ']': '[', '}': '{'}
        openers = set('([{')
        closers = set(')]}')

        for i, line in enumerate(self.lines, 1):
            in_str = None
            j = 0
            while j < len(line):
                ch = line[j]
                # Track string context to avoid false positives
                if in_str:
                    if ch == in_str and (j == 0 or line[j-1] != '\\'):
                        in_str = None
                elif ch in ('"', "'"):
                    in_str = ch
                elif ch in openers:
                    stack.append((ch, i))
                elif ch in closers:
                    if not stack:
                        self.errors.append((i, f"Unmatched closing bracket/brace '{ch}'."))
                    elif stack[-1][0] != matching[ch]:
                        self.errors.append((i, f"Mismatched bracket: expected closing for '{stack[-1][0]}' but got '{ch}'."))
                        stack.pop()
                    else:
                        stack.pop()
                j += 1
            if in_str:
                self.errors.append((i, f"Unclosed string literal (quote '{in_str}' not closed)."))

        for sym, line_no in stack:
            self.errors.append((line_no, f"Unclosed opening bracket/brace '{sym}'."))

    # ─────────────────────────────────────────────
    # 8.   Conditional Expression Validation
    # ─────────────────────────────────────────────
    def check_conditions(self):
        cond_pattern = re.compile(r'^(if|elif|while)\s+(.+?)\s*:')
        relop = re.compile(r'[><=!]=?|<|>')
        for i, line in enumerate(self.lines, 1):
            m = cond_pattern.match(line.strip())
            if m:
                cond = m.group(2)
                if not relop.search(cond):
                    self.warnings.append((i, f"Arithmetic expression used in condition '{cond}'. "
                                             f"Consider using a relational expression."))

    # ─────────────────────────────────────────────
    # 9.   Input Statement Validation
    # ─────────────────────────────────────────────
    def check_input_statements(self):
        valid_casts = ('int', 'float', 'str', 'list', 'tuple', 'set')
        input_line = re.compile(r'=\s*(.+input\(.+)')
        for i, line in enumerate(self.lines, 1):
            stripped = line.strip()
            if 'input(' not in stripped:
                continue
            # bare input() usage: fine
            # cast(input(...)) forms: validate cast name
            m = re.search(r'(\w+)\(input\(', stripped)
            if m:
                cast = m.group(1)
                if cast != 'input' and cast not in valid_casts and cast not in KEYWORDS:
                    self.errors.append((i, f"Unsupported cast '{cast}' used with input()."))
            # Check closing parens balance handled by bracket checker already

    # ─────────────────────────────────────────────
    # 10.  Print Statement Validation
    # ─────────────────────────────────────────────
    def check_print_statements(self):
        for i, line in enumerate(self.lines, 1):
            stripped = line.strip()
            if not stripped.startswith('print('):
                continue
            if not stripped.endswith(')'):
                self.errors.append((i, "print() statement does not have a closing parenthesis."))
                continue
            # f-string brace check
            fstring_match = re.findall(r'f"([^"]*)"', stripped)
            for fs in fstring_match:
                opens = fs.count('{')
                closes = fs.count('}')
                if opens != closes:
                    self.errors.append((i, f"Unmatched braces in f-string: '{fs}'."))

    # ─────────────────────────────────────────────
    # 11.  Loop Validation
    # ─────────────────────────────────────────────
    def check_loops(self):
        known_vars = set()
        valid_iterables = {'range', 'list', 'tuple', 'set', 'str', 'dict'}
        for i, line in enumerate(self.lines, 1):
            stripped = line.strip()
            # Track assignments
            assign_m = re.match(r'^([a-zA-Z_]\w*)\s*=', stripped)
            if assign_m:
                known_vars.add(assign_m.group(1))

            # for loop
            for_m = re.match(r'^for\s+(\w+)\s+in\s+(.+?)\s*:', stripped)
            if for_m:
                var = for_m.group(1)
                iterable = for_m.group(2).strip()
                # Project rule: loop var must not already exist
                if var in known_vars:
                    self.warnings.append((i, f"Loop variable '{var}' already defined in prior code."))
                known_vars.add(var)
                # Check iterable
                iter_base = re.match(r'(\w+)', iterable)
                if iter_base:
                    base = iter_base.group(1)
                    if base not in valid_iterables and base not in known_vars and not iterable.isdigit():
                        self.warnings.append((i, f"Iterable '{iterable}' in for loop may not be supported."))

    # ─────────────────────────────────────────────
    # Run all checks
    # ─────────────────────────────────────────────
    def run_all(self):
        self.check_variable_names()
        self.check_operators()
        self.check_indentation()
        self.check_brackets_quotes()
        self.check_conditions()
        self.check_input_statements()
        self.check_print_statements()
        self.check_loops()
        return self.errors, self.warnings