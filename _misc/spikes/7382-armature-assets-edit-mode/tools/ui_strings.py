# SPDX-License-Identifier: GPL-2.0-or-later
"""Lists user-visible strings of the add-on that still say "part": every string literal (class docstrings are tooltips) that is not a comment, a print, a key or a module docstring."""
import ast, glob, re, sys, os
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bfa_rigging")
word = re.compile(r"\b[Pp]arts?\b")
total = 0
for f in sorted(glob.glob(os.path.join(root, "*.py"))):
    tree = ast.parse(open(f, encoding="utf-8").read())
    skip = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            doc = n.body[0].value
            if not (isinstance(n, ast.FunctionDef) and n.name == "description"):
                skip.add(id(doc))
        if isinstance(n, ast.ClassDef) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            bases = " ".join(ast.unparse(b) for b in n.bases)
            if "Operator" not in bases and "Panel" not in bases and "Menu" not in bases:
                skip.add(id(n.body[0].value))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print":
            for s in ast.walk(n):
                skip.add(id(s))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip and word.search(n.value) and " " in n.value.strip() or (
                isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip and n.value in ("Part", "Parts", "part", "parts ")):
            total += 1
            print("%s:%d: %r" % (os.path.basename(f), n.lineno, n.value))
print("total", total)
