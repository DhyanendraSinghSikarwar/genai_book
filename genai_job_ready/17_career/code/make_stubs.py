"""Write practice/<name>.py with signatures and docstrings only. Never overwrites."""
import ast
import sys
from pathlib import Path

HERE = Path(__file__).parent
DRILLS = ["topk", "bm25", "chunking", "retry", "token_bucket", "agent_loop",
          "stream_parser", "lru", "bpe", "tfidf", "metrics", "stats", "logreg"]


class Strip(ast.NodeTransformer):
    def visit_FunctionDef(self, node):
        doc = node.body[:1] if ast.get_docstring(node) else []
        node.body = doc + [ast.parse("raise NotImplementedError").body[0]]
        return node


def stub(source: str) -> str:
    tree = Strip().visit(ast.parse(source))
    # Exception classes keep their bodies: they are part of the question.
    for cls in (n for n in ast.parse(source).body if isinstance(n, ast.ClassDef)):
        if any(getattr(b, "id", "") == "Exception" for b in cls.bases):
            tree.body = [cls if getattr(n, "name", "") == cls.name else n for n in tree.body]
    return ast.unparse(ast.fix_missing_locations(tree)) + "\n"


if __name__ == "__main__":
    names = sys.argv[1:] or DRILLS
    out = HERE / "practice"
    out.mkdir(exist_ok=True)
    for name in names:
        if name not in DRILLS:
            sys.exit(f"unknown drill {name!r}; choose from {DRILLS}")
        target = out / f"{name}.py"
        if target.exists():
            print("kept", target.name)
        else:
            target.write_text(stub((HERE / f"{name}.py").read_text()))
            print("wrote", target.name)
