"""
grammar_parser.py
=================
Grammar for transformed Python assignment statements:

  P0:  S' -> S           (augmented start)
  P1:  S  -> id = E
  P2:  E  -> E + T
  P3:  E  -> E - T
  P4:  E  -> T
  P5:  T  -> T * F
  P6:  T  -> T / F
  P7:  T  -> F
  P8:  F  -> ( E )
  P9:  F  -> id
  P10: F  -> num

Terminals   : id  num  =  +  -  *  /  (  )  $
Non-terminals: S'  S  E  T  F
"""

# ── Productions (index = production number) ─────────────────
PRODS = [
    ("S'", ["S"]),            # 0
    ("S",  ["id", "=", "E"]), # 1
    ("E",  ["E", "+", "T"]),  # 2
    ("E",  ["E", "-", "T"]),  # 3
    ("E",  ["T"]),             # 4
    ("T",  ["T", "*", "F"]),  # 5
    ("T",  ["T", "/", "F"]),  # 6
    ("T",  ["F"]),             # 7
    ("F",  ["(", "E", ")"]),  # 8
    ("F",  ["id"]),            # 9
    ("F",  ["num"]),           # 10
    ("COND", ["E", ">", "E"]),               # 11 condition: E > E
    ("S", ["if", "COND", ":"]),               # 12 if-statement (single-line)
    ("S", ["print", "(", "id", ")"]),        # 13 print call
    ("S", ["for", "id", "in", "range", "(", "num", ")", ":"]),  # 14 for-loop header
]

PRODUCTIONS = PRODS
TERMINALS     = {"id", "num", "=", "+", "-", "*", "/", "(", ")", "$",
                 "if", "for", "print", "in", "range", ":", ">"}
NON_TERMINALS = {"S'", "S", "E", "T", "F", "COND"}

GRAMMAR = {}
for lhs, rhs in PRODS:
    GRAMMAR.setdefault(lhs, []).append(rhs)


# ── FIRST sets ───────────────────────────────────────────────
def compute_first():
    first = {nt: set() for nt in NON_TERMINALS}
    for t in TERMINALS:
        first[t] = {t}
    changed = True
    while changed:
        changed = False
        for lhs, rhss in GRAMMAR.items():
            for rhs in rhss:
                for sym in rhs:
                    before = len(first[lhs])
                    first[lhs] |= first.get(sym, {sym}) - {"e"}
                    if len(first[lhs]) > before:
                        changed = True
                    if "e" not in first.get(sym, set()):
                        break
                else:
                    first[lhs].add("e")
    return first

FIRST = compute_first()

def first_of(symbols):
    result = set()
    for sym in symbols:
        result |= FIRST.get(sym, {sym}) - {"e"}
        if "e" not in FIRST.get(sym, set()):
            break
    else:
        result.add("e")
    return result


# ── LR(1) closure and goto ───────────────────────────────────
# An LR(1) item is a tuple: (lhs, rhs_as_tuple, dot_position, lookahead)

def closure(items):
    result = set(items)
    queue  = list(items)
    while queue:
        lhs, rhs, dot, la = queue.pop()
        if dot >= len(rhs):
            continue
        B = rhs[dot]
        if B not in GRAMMAR:
            continue
        beta = list(rhs[dot+1:]) + [la]
        for new_la in first_of(beta) - {"e"}:
            for prod in GRAMMAR[B]:
                new_item = (B, tuple(prod), 0, new_la)
                if new_item not in result:
                    result.add(new_item)
                    queue.append(new_item)
    return frozenset(result)

def goto(state, symbol):
    moved = {(l, r, d+1, la) for (l, r, d, la) in state if d < len(r) and r[d] == symbol}
    return closure(moved) if moved else None


# ── Build LR(1) canonical collection ────────────────────────
def build_lr1():
    start  = closure({("S'", ("S",), 0, "$")})
    states = [start]
    idx    = {start: 0}
    trans  = {}
    queue  = [start]
    syms   = list(TERMINALS | NON_TERMINALS)
    while queue:
        state = queue.pop(0)
        sid   = idx[state]
        for sym in syms:
            nxt = goto(state, sym)
            if nxt is None:
                continue
            if nxt not in idx:
                idx[nxt] = len(states)
                states.append(nxt)
                queue.append(nxt)
            trans[(sid, sym)] = idx[nxt]
    return states, trans


# ── ACTION / GOTO table from any set of states + transitions ─
def build_tables(states, trans):
    action = {}
    goto_t = {}
    for sid, state in enumerate(states):
        for (lhs, rhs, dot, la) in state:
            if dot < len(rhs):
                sym = rhs[dot]
                if sym in TERMINALS and (sid, sym) in trans:
                    action[(sid, sym)] = ('s', trans[(sid, sym)])
                elif sym in NON_TERMINALS and (sid, sym) in trans:
                    goto_t[(sid, sym)] = trans[(sid, sym)]
            else:
                if lhs == "S'" and la == "$":
                    action[(sid, "$")] = ('acc',)
                else:
                    pno = next(i for i, (l, r) in enumerate(PRODS)
                               if l == lhs and tuple(r) == rhs)
                    action[(sid, la)] = ('r', pno)
    return action, goto_t


# ── Build LALR(1) by merging states with the same core ───────
def build_lalr1(lr1_states, lr1_trans):
    # core = items without lookahead
    core_of = lambda state: frozenset((l, r, d) for (l, r, d, _) in state)

    # group LR(1) state ids that share the same core
    groups = {}
    for sid, state in enumerate(lr1_states):
        c = core_of(state)
        groups.setdefault(c, []).append(sid)

    old_to_new = {}
    merged_states = []
    for group in groups.values():
        new_id = len(merged_states)
        for old_id in group:
            old_to_new[old_id] = new_id
        # union lookaheads for every core item across all states in group
        merged = {}
        for old_id in group:
            for (l, r, d, la) in lr1_states[old_id]:
                merged.setdefault((l, r, d), set()).add(la)
        merged_state = frozenset((l, r, d, la)
                                 for (l, r, d), las in merged.items()
                                 for la in las)
        merged_states.append(merged_state)

    # translate transitions
    merged_trans = {(old_to_new[s], sym): old_to_new[t]
                    for (s, sym), t in lr1_trans.items()}

    action, goto_t = build_tables(merged_states, merged_trans)
    return merged_states, action, goto_t


# ── Parser ───────────────────────────────────────────────────
def parse_with_tables(tokens, action, goto_t):
    stack = [0]
    node_stack = []
    i = 0
    while True:
        s = stack[-1]
        tok = tokens[i] if i < len(tokens) else "$"
        act = action.get((s, tok))
        if act is None:
            return False, f"Error: unexpected '{tok}' in state {s}"
        if act[0] == 's':
            stack.append(act[1])
            node_stack.append(ParseTreeNode(tok))
            i += 1
        elif act[0] == 'r':
            lhs, rhs = PRODS[act[1]]
            children = []
            for _ in rhs:
                stack.pop()
                if node_stack:
                    children.insert(0, node_stack.pop())
            node = ParseTreeNode(lhs, children)
            stack.append(goto_t[(stack[-1], lhs)])
            node_stack.append(node)
        elif act[0] == 'acc':
            return True, "Accepted"


def lr1_parser(tokens, action, goto_t):
    return parse_with_tables(tokens, action, goto_t)


class Parser:
    def __init__(self, action, goto_t):
        self.action = action
        self.goto_t = goto_t

    def parse(self, tokens):
        return parse_with_tables(tokens, self.action, self.goto_t)


class ParseTreeNode:
    def __init__(self, symbol, children=None):
        self.symbol = symbol
        self.children = children or []

    def pretty(self, indent=0):
        lines = [self.symbol]
        for child in self.children:
            for line in child.pretty(indent + 1).split('\n'):
                lines.append(('  ' * (indent + 1)) + line)
        return '\n'.join(lines)


def build_parse_tree(tokens, action, goto_t):
    stack = [0]
    node_stack = []
    i = 0
    while True:
        s = stack[-1]
        tok = tokens[i] if i < len(tokens) else "$"
        act = action.get((s, tok))
        if act is None:
            return None, f"Error: unexpected '{tok}' in state {s}"
        if act[0] == 's':
            stack.append(act[1])
            node_stack.append(ParseTreeNode(tok))
            i += 1
        elif act[0] == 'r':
            lhs, rhs = PRODS[act[1]]
            children = []
            for _ in rhs:
                stack.pop()
                if node_stack:
                    children.insert(0, node_stack.pop())
            node = ParseTreeNode(lhs, children)
            stack.append(goto_t[(stack[-1], lhs)])
            node_stack.append(node)
        elif act[0] == 'acc':
            if node_stack:
                return node_stack[-1], None
            return ParseTreeNode("S'"), None


# ── Pretty printers ──────────────────────────────────────────
def fmt_item(l, r, d, la):
    rhs = list(r); rhs.insert(d, "*")   # * = dot marker
    return f"  [{l} -> {' '.join(rhs)}, {la}]"

def print_states(states, title):
    print(f"\n{'='*58}")
    print(f"  {title}")
    print(f"  Canonical Collection of Items")
    print(f"{'='*58}")
    for sid, state in enumerate(states):
        print(f"\n  I{sid}:")
        for (l, r, d, la) in sorted(state, key=lambda x: (x[0], x[1], x[2], x[3])):
            print(fmt_item(l, r, d, la))

def print_table(action, goto_t, title):
    print(f"\n{'='*58}")
    print(f"  {title} — ACTION / GOTO Table")
    print(f"{'='*58}")
    all_states = sorted(set(s for (s,_) in list(action)+list(goto_t)))
    terms = sorted(TERMINALS)
    nts   = sorted(NON_TERMINALS - {"S'"})
    hdr = f"  {'St':>3} |" + "".join(f"{t:>5}" for t in terms) + " |" + "".join(f"{n:>5}" for n in nts)
    print(hdr); print("  " + "-"*(len(hdr)-2))
    for s in all_states:
        row = f"  {s:>3} |"
        for t in terms:
            a = action.get((s, t), "")
            cell = (f"s{a[1]}" if a and a[0]=='s' else
                    f"r{a[1]}" if a and a[0]=='r' else
                    "acc"     if a and a[0]=='acc' else "")
            row += f"{cell:>5}"
        row += " |"
        for n in nts:
            g = str(goto_t.get((s, n), ""))
            row += f"{g:>5}"
        print(row)


# ── Build everything ─────────────────────────────────────────
LR1_STATES, LR1_TRANS        = build_lr1()
LR1_ACTION,  LR1_GOTO        = build_tables(LR1_STATES, LR1_TRANS)
LALR_STATES, LALR_ACTION, LALR_GOTO = build_lalr1(LR1_STATES, LR1_TRANS)

LALR1_STATES = LALR_STATES
LALR1_ACTION = LALR_ACTION
LALR1_GOTO = LALR_GOTO

lr1_parser = Parser(LR1_ACTION, LR1_GOTO)
lalr1_parser = Parser(LALR_ACTION, LALR_GOTO)
print_canonical_items = print_states
print_parsing_table = print_table


# ── Main ─────────────────────────────────────────────────────
if __name__ == "__main__":

    print("\n" + "="*58)
    print("  Grammar")
    print("="*58)
    for i, (lhs, rhs) in enumerate(PRODS):
        print(f"  P{i:>2}: {lhs} -> {' '.join(rhs)}")

    print_states(LR1_STATES,  "LR(1)")
    print_table (LR1_ACTION,  LR1_GOTO,  "LR(1)")

    print_states(LALR_STATES, "LALR(1)  [LR(1) states merged by core; lookaheads unioned]")
    print_table (LALR_ACTION, LALR_GOTO, "LALR(1)")

    tests = [
        (["id","=","id","+","id","$"],          "a = b + c"),
        (["id","=","id","+","num","$"],         "i = i + 1"),
        (["id","=","num","$"],                  "x = 5"),
        (["id","=","id","*","id","+","num","$"],"a = b*c + 1"),
        (["id","=","(","id","+","num",")","$"], "x = (a + 2)"),
        (["id","=","id","+","*","$"],           "BAD: a = b +* c"),
    ]
    print("\n" + "="*58)
    print("  Parse Test Results  (LALR(1) table)")
    print("="*58)
    for toks, label in tests:
        ok, msg = lalr1_parser.parse(toks)
        print(f"  {'OK' if ok else 'NO'}  {label}")
        if not ok: print(f"      {msg}")