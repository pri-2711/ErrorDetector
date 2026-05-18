import streamlit as st
from lexer import Lexer
from syntax_checker import SyntaxChecker
from main import tokenize_for_parser, SAMPLE_CORRECT, SAMPLE_WITH_ERRORS
from grammar_parser import (
    build_parse_tree,
    LALR1_ACTION, LALR1_GOTO,
    LR1_ACTION, LR1_GOTO,
    print_parsing_table,
)
import io
import contextlib


def tree_to_dot(node):
    parts = []
    edges = []
    counter = {'c': 0}

    def walk(n):
        cid = f"n{counter['c']}"
        counter['c'] += 1
        label = n.symbol.replace('"', '\\"')
        parts.append(f'{cid} [label="{label}"];')
        for child in n.children:
            child_id = walk(child)
            edges.append(f"{cid} -> {child_id};")
        return cid

    walk(node)
    dot = "digraph G {\n" + "\n".join(parts + edges) + "\n}"
    return dot


st.set_page_config(page_title="Compiler Design — Syntax UI", layout="wide")
st.title("Compiler Design — Basic Streamlit UI")
st.write("A simple interface to run lexical analysis, syntax checks and show parse trees.")

col1, col2 = st.columns([2, 1])

with col2:
    st.header("Samples")
    if st.button("Load correct sample"):
        st.session_state['src'] = SAMPLE_CORRECT

    if st.button("Load sample with errors"):
        st.session_state['src'] = SAMPLE_WITH_ERRORS

    if st.button("Clear"):
        st.session_state['src'] = ""


# FIXED SESSION STATE WARNING
if 'src' not in st.session_state:
    st.session_state['src'] = SAMPLE_CORRECT


with col1:
    src = st.text_area(
        "Source code",
        height=360,
        key='src'
    )


# ADDED BACK RUN BUTTON
run = st.button("Run Analysis")
if run:
    st.session_state['analysis_run'] = True

if run or st.session_state.get('analysis_run', False):

    lexer = Lexer(src)
    lexer.tokenize()

    tab_lex, tab_syntax, tab_parse, tab_table = st.tabs([
        "Lexical Analysis",
        "Syntax Checking",
        "Grammar Parsing",
        "Parsing Table",
    ])


    with tab_lex:
        st.subheader("Token List")
        toks = []

        for t in lexer.tokens:
            toks.append({
                'value': t.value,
                'type': t.type,
                'line': t.line
            })

        st.table(toks)

        st.subheader("Symbol Table")

        entries = []

        for name, info in lexer.symbol_table.entries.items():
            entries.append({
                'name': name,
                'line': info['line'],
                'scope': info['scope'],
                'type': info['type']
            })

        st.table(entries if entries else [{"info": "(empty)"}])

        st.subheader("Transformed Statements")

        st.table([
            {'line': ln, 'stmt': s}
            for ln, s in lexer.transformed_statements
        ])


    with tab_syntax:

        st.subheader("Syntax Checks")

        checker = SyntaxChecker(src, lexer.tokens)

        errors, warnings = checker.run_all()

        st.subheader("Errors")

        if errors:
            st.table([
                {'line': ln, 'message': msg}
                for ln, msg in errors
            ])
        else:
            st.success("No errors detected.")


        st.subheader("Warnings")

        if warnings:
            st.table([
                {'line': ln, 'message': msg}
                for ln, msg in warnings
            ])
        else:
            st.info("No warnings.")



    with tab_parse:

        parser_choice = st.radio(
            "Choose parser",
            ["LALR(1)", "LR(1)"],
            key="parser_choice"
        )

        action_map = {
            'LALR(1)': (LALR1_ACTION, LALR1_GOTO),
            'LR(1)': (LR1_ACTION, LR1_GOTO),
        }

        chosen_action, chosen_goto = action_map[parser_choice]

        st.subheader(f"Grammar Parsing ({parser_choice})")

        parse_results = []


        for ln, stmt in lexer.transformed_statements:

            tok_stream = tokenize_for_parser(stmt)

            if len(tok_stream) <= 1:
                continue

            tree, err = build_parse_tree(
                list(tok_stream),
                chosen_action,
                chosen_goto
            )

            accepted = tree is not None and err is None

            parse_results.append({
                'line': ln,
                'stmt': stmt,
                'accepted': accepted,
                'error': err or ''
            })


            with st.expander(f"Line {ln}: {stmt}"):

                st.write(f"Accepted: {accepted}")

                if err:
                    st.error(err)


                if tree:
                    st.subheader("Parse Tree (text)")
                    st.code(tree.pretty())

                    st.subheader("Parse Tree (graph)")

                    try:
                        dot = tree_to_dot(tree)
                        st.graphviz_chart(dot)

                    except Exception:
                        st.write(
                            "Could not render graph visualization."
                        )


        st.subheader("Summary")

        st.table(
            parse_results
            if parse_results
            else [{"info": "No grammar statements found."}]
        )



    with tab_table:

        st.subheader("Parsing Table (choose view)")

        table_choice = st.radio(
            "Table to view",
            ["LALR(1)", "LR(1)"],
            index=0
        )


        if table_choice == "LALR(1)":

            st.markdown("**LALR(1) ACTION/GOTO**")

            buf = io.StringIO()

            with contextlib.redirect_stdout(buf):
                print_parsing_table(
                    LALR1_ACTION,
                    LALR1_GOTO,
                    "LALR(1)"
                )

            st.code(buf.getvalue())


        elif table_choice == "LR(1)":

            st.markdown("**LR(1) ACTION/GOTO**")

            buf2 = io.StringIO()

            with contextlib.redirect_stdout(buf2):
                print_parsing_table(
                    LR1_ACTION,
                    LR1_GOTO,
                    "LR(1)"
                )

            st.code(buf2.getvalue())


st.markdown("---")

st.caption(
    "Streamlit UI for the Compiler Design project — "
    "basic visualization of tokens, symbol table, "
    "syntax checks and parse trees."
)