"""
Main driver: runs all phases of the CD project pipeline
"""
from lexer import Lexer
from syntax_checker import SyntaxChecker
from grammar_parser import (
    lr1_parser, lalr1_parser, LR1_ACTION, LR1_GOTO,
    LALR1_ACTION, LALR1_GOTO, LR1_STATES, LALR1_STATES,
    PRODUCTIONS, print_canonical_items, print_parsing_table,
    build_parse_tree
)


def tokenize_for_parser(transformed_stmt):
    """
    Map a transformed statement string like  'id = id + num'
    into a token list for the LR parser.
    """
    mapping = {
        'id': 'id', 'num': 'num', 'str': 'id',
        '=': '=', '+': '+', '-': '-', '*': '*', '/': '/',
        '(': '(', ')': ')',
        'if': 'if', 'for': 'for', 'print': 'print', 'in': 'in', 'range': 'range',
        '>': '>', ':': ':'
    }
    parts = transformed_stmt.split()
    result = []
    for p in parts:
        if p in mapping:
            result.append(mapping[p])
    result.append('$')
    return result


def analyze(source_code, verbose=True):
    sep = "═" * 65

    print(f"\n{sep}")
    print("  COMPILER DESIGN PROJECT")
    print("  Python Syntax Error Detector")
    print(sep)

    # ── PHASE 1: Lexical Analysis ──────────────────────────────
    print("\n1: Lexical Analysis")
    lex = Lexer(source_code)
    tokens = lex.tokenize()

    print("\n  Token List:")
    for tok in lex.get_token_list():
        print(f"    {tok}")

    print("\n  Symbol Table:")
    print(lex.symbol_table.display())

    print("\n  Transformed Statements:")
    for line_no, stmt in lex.transformed_statements:
        print(f"    Line {line_no:>2}: {stmt}")

    # ── PHASE 2: Syntax Checking ───────────────────────────────
    print(f"\n2: Syntax Rule Checking")
    checker = SyntaxChecker(source_code, tokens)
    errors, warnings = checker.run_all()

    if errors:
        print("\n  Errors detected:")
        for line_no, msg in errors:
            print(f"    Line {line_no}: {msg}")
    else:
        print("\n  ✓ No syntax errors detected.")

    if warnings:
        print("\n  ⚠ Warnings / Suggestions:")
        for line_no, msg in warnings:
            print(f"    Line {line_no}: {msg}")

    # ── PHASE 3: Grammar Parsing ───────────────────────────────
    print(f"\n3: Grammar Parsing (LR(1) / LALR(1))")

    grammar_results = []
    for line_no, stmt in lex.transformed_statements:
        tok_stream = tokenize_for_parser(stmt)
        if len(tok_stream) <= 1:   # only '$'
            continue

        # Try LR(1)
        ok_lr1, r1   = lr1_parser.parse(tok_stream)
        ok_la, r_la  = lalr1_parser.parse(tok_stream)

        status = "✓ ACCEPTED" if (ok_lr1 or ok_la) else "✗ REJECTED"
        grammar_results.append((line_no, stmt, ok_lr1, ok_la))

        print(f"\n  Line {line_no}: '{stmt}'")
        print(f"    LR(1)  : {'✓ Accepted' if ok_lr1 else '✗ Rejected'}")
        print(f"    LALR(1): {'✓ Accepted' if ok_la  else '✗ Rejected'}")
        if not ok_lr1:
            print(f"    LR(1) Error  : {r1}")

        # Parse tree
        tree, err = build_parse_tree(list(tok_stream), LALR1_ACTION, LALR1_GOTO)
        if tree:
            print(f"\n    Parse Tree:")
            for ln in tree.pretty(2).split('\n'):
                print(f"    {ln}")

    # ── PHASE 4: Final Report ──────────────────────────────────
    print(f"\n{sep}")
    print("  FINAL ERROR REPORT")
    print(sep)

    print("  Source input:")
    for ln, line in enumerate(source_code.splitlines(), start=1):
        print(f"    {ln:>3}: {line}")

    all_issues = errors + [(ln, f"[Warning] {m}") for ln, m in warnings]
    if not all_issues:
        print("\n  ✓ Program accepted — no issues found.")
    else:
        for ln, msg in sorted(all_issues, key=lambda x: x[0]):
            print(f"  Line {ln:>3}: {msg}")

    accepted = all(ok_lr1 or ok_la for _, _, ok_lr1, ok_la in grammar_results) if grammar_results else True
    if accepted:
        print(f"\n  Grammar verdict: ✓ All statements accepted by grammar.")
    else:
        print(f"\n  Grammar verdict: ✗ One or more statements rejected by grammar.")
        print("  Note: The syntax checker accepted the program, but the LR/LALR parser only handles a limited assignment-expression grammar.")
        print("        Statements like 'if', 'for', 'print', or other Python constructs are not included in that grammar, so they can be rejected even though the broader syntax analysis found no errors.")

    print(f"\n{sep}")

    return errors, warnings, grammar_results


# ─────────────────────────────────────────────────
# Sample programs
# ─────────────────────────────────────────────────

SAMPLE_CORRECT = """\
x = 5
y = x + 3
z = (x - y) * 2
if x > 0:
    print(x)
for i in range(5):
    print(i)
"""

SAMPLE_WITH_ERRORS = """\
2var = 5
if = 10
a = b +* c
x = (y + z
if a + 5:
    print(x)
    print(f"value {x")
"""

if __name__ == "__main__":
    print("\n" + "━"*65)
    print("  TEST 1: Correct Program")
    print("━"*65)
    analyze(SAMPLE_CORRECT)

    print("\n" + "━"*65)
    print("  TEST 2: Program with Errors")
    print("━"*65)
    analyze(SAMPLE_WITH_ERRORS)