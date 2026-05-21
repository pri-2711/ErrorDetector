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
        self.statement_types = {}
        self.defined_vars = set()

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
        indent_char = None  # 'space' or 'tab'
        indent_stack = [0]
        pending_block = False
        conditional_chain_indent = None
        last_conditional_line = None

        def reset_conditional_chain(current_indent):
            nonlocal conditional_chain_indent, last_conditional_line
            if conditional_chain_indent is not None and current_indent < conditional_chain_indent:
                conditional_chain_indent = None
                last_conditional_line = None

        for i, line in enumerate(self.lines, 1):
            if not line.strip():
                continue
            raw_indent = len(line) - len(line.lstrip())
            leading = line[:raw_indent]

            # Rule 4: detect mixed indentation
            if leading:
                has_space = ' ' in leading
                has_tab = '\t' in leading
                if has_space and has_tab:
                    self.errors.append((i, "Mixed spaces and tabs in indentation."))
                elif indent_char is None:
                    indent_char = 'tab' if has_tab else 'space'
                elif has_tab and indent_char == 'space':
                    self.errors.append((i, "Inconsistent indentation: expected spaces, found tab."))
                elif has_space and indent_char == 'tab':
                    self.errors.append((i, "Inconsistent indentation: expected tabs, found space."))

            stripped = line.strip()
            reset_conditional_chain(raw_indent)

            if raw_indent > indent_stack[-1]:
                if not pending_block:
                    self.errors.append((i, f"Unexpected indentation at line {i}."))
                indent_stack.append(raw_indent)
            elif raw_indent < indent_stack[-1]:
                while len(indent_stack) > 1 and raw_indent < indent_stack[-1]:
                    indent_stack.pop()
                if raw_indent != indent_stack[-1]:
                    self.errors.append((i, f"Unexpected indentation at line {i}."))
            elif pending_block and raw_indent == indent_stack[-1]:
                self.errors.append((i, "Expected indented block after colon but found no indentation."))

            if stripped.endswith(':'):
                if re.match(r'^(if|elif|else|for|while|def|class|try|except|finally|with)\b', stripped):
                    pending_block = True
                else:
                    self.errors.append((i, f"Unexpected colon at end of line: '{stripped}'."))
                    pending_block = False
            else:
                pending_block = False

            if re.match(r'^if\b', stripped) or re.match(r'^elif\b', stripped):
                if conditional_chain_indent is None or raw_indent == conditional_chain_indent:
                    conditional_chain_indent = raw_indent
                    last_conditional_line = i
                else:
                    self.errors.append((i, "'elif' or 'if' must align with the start of the conditional chain."))
            elif re.match(r'^else\b', stripped):
                if conditional_chain_indent is None:
                    self.errors.append((i, "'else' without matching 'if' at the same indentation level."))
                elif raw_indent != conditional_chain_indent:
                    self.errors.append((i, "'else' must align with the corresponding 'if' or 'elif' statement."))
                else:
                    last_conditional_line = i

            if stripped and not stripped.endswith(':'):
                pending_block = False

    # ─────────────────────────────────────────────
    # 6.   If/Else Block Indentation Validation
    # ─────────────────────────────────────────────
    def check_if_else_block_indentation(self):
        conditional_line = re.compile(r'^(if|elif|else)\b.*:$')
        chain_line = re.compile(r'^(else|elif)\b.*:$')

        for i, line in enumerate(self.lines, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            if not re.match(r'^(if|elif)\b.*:$', stripped):
                continue

            base_indent = len(line) - len(line.lstrip())
            invalid_statements = []
            found_chain = False

            for j in range(i + 1, len(self.lines) + 1):
                next_line = self.lines[j - 1]
                next_stripped = next_line.strip()
                if not next_stripped or next_stripped.startswith('#'):
                    continue
                next_indent = len(next_line) - len(next_line.lstrip())

                if next_indent == base_indent and chain_line.match(next_stripped):
                    found_chain = True
                    break

                if next_indent <= base_indent and not conditional_line.match(next_stripped):
                    invalid_statements.append((j, next_stripped))

            if found_chain:
                for line_no, stmt in invalid_statements:
                    self.errors.append((line_no, f"Statement between '{stripped.split()[0]}' and corresponding 'else' must be indented."))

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
    # 7.   Statement Type Identification
    # ─────────────────────────────────────────────
    def _identify_statement_type(self, stripped):
        if re.match(r'^(if|elif)\b.*:$', stripped):
            return 'conditional'
        if re.match(r'^else\b\s*:$', stripped):
            return 'conditional'
        if re.match(r'^for\b.*:$', stripped):
            return 'loop'
        if re.match(r'^while\b.*:$', stripped):
            return 'loop'
        if re.match(r'^print\s*\(', stripped):
            return 'print'
        if 'input(' in stripped:
            return 'input'
        if re.match(r'^[a-zA-Z_]\w*\s*=', stripped):
            return 'assignment'
        return 'statement'

    def check_statement_types(self):
        for i, line in enumerate(self.lines, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            self.statement_types[i] = self._identify_statement_type(stripped)

    # ─────────────────────────────────────────────
    # 8.   Statement-Specific Syntax Validation
    # ─────────────────────────────────────────────
    def check_statement_syntax(self):
        for i, line in enumerate(self.lines, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue

            if re.match(r'^(if|elif)\b', stripped):
                if not stripped.endswith(':'):
                    self.errors.append((i, "Missing ':' at end of conditional statement."))
                if re.match(r'^elif\b.*:$', stripped) and 'if' not in stripped:
                    pass
            elif re.match(r'^else\b', stripped):
                if not stripped.endswith(':'):
                    self.errors.append((i, "Missing ':' at end of else statement."))
                if re.search(r'^else\b.*\S', stripped[:-1]):
                    self.errors.append((i, "'else' cannot have a condition."))
            elif re.match(r'^for\b', stripped):
                if not stripped.endswith(':'):
                    self.errors.append((i, "Missing ':' at end of for loop."))
                if ' in ' not in stripped:
                    self.errors.append((i, "Invalid for-loop syntax: missing 'in'."))
            elif re.match(r'^while\b', stripped):
                if not stripped.endswith(':'):
                    self.errors.append((i, "Missing ':' at end of while loop."))
                if re.match(r'^while\s*:\s*$', stripped):
                    self.errors.append((i, "Missing condition in while loop."))
            elif self.statement_types.get(i) == 'assignment':
                if '=' not in stripped or '==' in stripped:
                    continue
                parts = stripped.split('=', 1)
                if not parts[0].strip():
                    self.errors.append((i, "Assignment missing left-hand side."))
                if not parts[1].strip():
                    self.errors.append((i, "Assignment missing right-hand side."))

    # ─────────────────────────────────────────────
    # 9.   RHS Variable Definition Validation
    # ─────────────────────────────────────────────
    def check_rhs_definitions(self):
        defined = set()
        builtins = set(KEYWORDS) | {'True', 'False', 'None'}
        for i, line in enumerate(self.lines, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue

            stype = self.statement_types.get(i)
            if stype == 'assignment':
                m = re.match(r'^([a-zA-Z_]\w*)\s*=\s*(.+)$', stripped)
                if m:
                    lhs = m.group(1)
                    rhs = m.group(2)
                    for name in re.findall(r'\b([a-zA-Z_]\w*)\b', rhs):
                        if name == lhs or name in builtins:
                            continue
                        if name not in defined:
                            self.errors.append((i, f"Variable '{name}' used before assignment."))
                    defined.add(lhs)
                continue

            if stype == 'loop':
                if stripped.startswith('for '):
                    m = re.match(r'^for\s+([a-zA-Z_]\w*)\s+in\s+(.+):$', stripped)
                    if m:
                        var = m.group(1)
                        iterable = m.group(2)
                        for name in re.findall(r'\b([a-zA-Z_]\w*)\b', iterable):
                            if name in builtins or name == var:
                                continue
                            if name not in defined:
                                self.errors.append((i, f"Iterable variable '{name}' used before assignment."))
                        defined.add(var)
                elif stripped.startswith('while '):
                    cond = stripped[len('while '):].rstrip(':').strip()
                    for name in re.findall(r'\b([a-zA-Z_]\w*)\b', cond):
                        if name in builtins:
                            continue
                        if name not in defined:
                            self.errors.append((i, f"Variable '{name}' used before assignment in while condition."))
                continue

            if stype == 'conditional':
                if stripped.startswith(('if ', 'elif ')):
                    cond = stripped.split(':', 1)[0].split(None, 1)[1]
                    for name in re.findall(r'\b([a-zA-Z_]\w*)\b', cond):
                        if name in builtins:
                            continue
                        if name not in defined:
                            self.errors.append((i, f"Variable '{name}' used before assignment in condition."))
                continue

            if stype == 'print':
                args = re.search(r'print\s*\((.*)\)', stripped)
                if args:
                    for name in re.findall(r'\b([a-zA-Z_]\w*)\b', args.group(1)):
                        if name in builtins:
                            continue
                        if name not in defined:
                            self.errors.append((i, f"Variable '{name}' used before assignment in print statement."))
                continue

            if stype == 'input':
                rhs = stripped
                for name in re.findall(r'\b([a-zA-Z_]\w*)\b', rhs):
                    if name in builtins or name == 'input':
                        continue
                    if name not in defined:
                        self.errors.append((i, f"Variable '{name}' used before assignment in input expression."))
                continue

    # ─────────────────────────────────────────────
    # 10.  Conditional Expression Validation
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
        self.check_statement_types()
        self.check_variable_names()
        self.check_operators()
        self.check_indentation()
        self.check_if_else_block_indentation()
        self.check_brackets_quotes()
        self.check_statement_syntax()
        self.check_rhs_definitions()
        self.check_conditions()
        self.check_input_statements()
        self.check_print_statements()
        self.check_loops()
        return self.errors, self.warnings