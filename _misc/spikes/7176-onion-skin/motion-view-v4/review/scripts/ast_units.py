"""List the functions / classes / top-level blocks whose AST differs between two code folders (comments and docstrings ignored).
usage: python ast_units.py <old motion_view dir> <new motion_view dir>"""
import ast, os, sys


class Strip(ast.NodeTransformer):
    def _strip(self, node):
        self.generic_visit(node)
        b = getattr(node, "body", None)
        if b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) and isinstance(b[0].value.value, str):
            node.body = b[1:] or [ast.Pass()]
        return node
    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = visit_Module = _strip


def units(tree, prefix=""):
    out = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[prefix + n.name] = ast.unparse(n)
        elif isinstance(n, ast.ClassDef):
            out.update(units(n, prefix + n.name + "."))
            out[prefix + n.name + ".<attrs>"] = "\n".join(ast.unparse(x) for x in n.body if not isinstance(x, (ast.FunctionDef, ast.ClassDef))) + repr([ast.unparse(b) for b in n.bases])
        else:
            out[prefix + "<top>"] = out.get(prefix + "<top>", "") + ast.unparse(n) + "\n"
    return out


A, B = sys.argv[1], sys.argv[2]
for fn in sorted(set(os.listdir(A)) | set(os.listdir(B))):
    if not fn.endswith(".py"):
        continue
    pa, pb = os.path.join(A, fn), os.path.join(B, fn)
    if not os.path.exists(pa) or not os.path.exists(pb):
        print("%-16s %s" % (fn, "NEW" if not os.path.exists(pa) else "REMOVED"))
        continue
    ua = units(Strip().visit(ast.parse(open(pa, encoding="utf-8").read())))
    ub = units(Strip().visit(ast.parse(open(pb, encoding="utf-8").read())))
    ch = [k + ("(+)" if k not in ua else "(-)" if k not in ub else "") for k in sorted(set(ua) | set(ub)) if ua.get(k) != ub.get(k)]
    if ch:
        print("%-16s %s" % (fn, ", ".join(ch)))
