"""Assemble BOOK.md from the chapter and project files. Run: python build_book.py

Stops with an error on an unclosed code fence, a link to a missing file
or a link to a missing section.
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "BOOK.md"

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
LINK = re.compile(r"(\]\()([^)\s]+)(\))")


def slug(text):
    """GitHub-style slug of a heading."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text).replace("`", "")
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def lines_with_state(path):
    """Yield (line, inside_code) and fail on an unclosed fence."""
    fence = None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = FENCE.match(line)
        if fence:
            if m and m[1][0] == fence[0] and len(m[1]) >= len(fence) and line.strip() == m[1]:
                fence = None
            yield line, True
        elif m:
            fence = m[1]
            yield line, True
        else:
            yield line, False
    if fence:
        sys.exit(f"unclosed code fence in {path.relative_to(ROOT)}")


def parts():
    """(file, anchor, heading shift) in reading order."""
    out = []
    for folder in sorted(ROOT.glob("[0-9][0-9]_*")):
        number = int(folder.name[:2])
        out.append((folder / "chapter.md", f"ch{number:02d}", 0))
        out.append((folder / f"project_P{number}.md", f"p{number:02d}", 1))
    out.append((ROOT / "capstone" / "capstone.md", "capstone", 0))
    out.append((ROOT / "TOOLS.md", "tools", 0))
    return out


def build():
    files = parts()
    anchor_of = {path.resolve(): anchor for path, anchor, _ in files}
    sections, toc, bodies, wanted = set(anchor_of.values()), [], [], []

    for path, anchor, shift in files:
        body, seen = [f'<a id="{anchor}"></a>', ""], {}
        for line, in_code in lines_with_state(path):
            if in_code:
                body.append(line)
                continue

            def rewrite(m, path=path, anchor=anchor):
                target = m[2]
                if re.match(r"[a-z]+:", target):
                    return m[0]
                name, _, fragment = target.partition("#")
                full = (path.parent / name).resolve() if name else path.resolve()
                if not full.exists():
                    sys.exit(f"missing file {target} in {path.relative_to(ROOT)}")
                if full in anchor_of:
                    new = anchor_of[full] + (f"-{fragment}" if fragment else "")
                    wanted.append((new, path))
                    return f"{m[1]}#{new}{m[3]}"
                new = os.path.relpath(full, ROOT) + ("/" if full.is_dir() else "")
                return f"{m[1]}{new}{'#' + fragment if fragment else ''}{m[3]}"

            line = LINK.sub(rewrite, line)
            h = HEADING.match(line)
            if not h:
                body.append(line)
                continue
            level, title = len(h[1]), h[2]
            key = slug(title)
            seen[key] = seen.get(key, -1) + 1
            if seen[key]:
                key = f"{key}-{seen[key]}"
            here = anchor if level == 1 else f"{anchor}-{key}"
            if level > 1:
                sections.add(here)
                body.append(f'<a id="{here}"></a>')
            if level == 1:
                indent = "  " if shift else ""
                toc.append(f"{indent}- [{title}](#{anchor})")
            elif level == 2 and anchor.startswith(("ch", "capstone")):
                toc.append(f"  - [{title}](#{here})")
            body.append(f"{'#' * min(level + shift, 6)} {title}")
            if level == 1 and anchor.startswith(("ch", "p", "capstone")):
                folder = path.parent.name
                body += ["", f"*File paths here are relative to `{folder}/`.*"]
        bodies.append("\n".join(body).rstrip())

    broken = sorted({f"#{a} in {p.relative_to(ROOT)}" for a, p in wanted if a not in sections})
    if broken:
        sys.exit("links to missing sections:\n" + "\n".join(broken))

    front = [
        "# Generative AI, Job Ready",
        "",
        "- Each chapter: theory, variations, production, code, failures, interview questions, revision, sources.",
        "- A project follows each chapter. The capstone and the tool index are at the end.",
        "- Runnable code is in each chapter's `code/` folder. Listen-only versions are the `spoken.md` files.",
        "- Code marked NOT RUN needs a paid account, a key, a GPU or a blocked download.",
        "",
        "## Contents",
        "",
        *toc,
    ]
    text = "\n\n---\n\n".join(["\n".join(front), *bodies]) + "\n"
    OUT.write_text(text, encoding="utf-8")
    print(f"{OUT.name}: {len(files)} parts, {len(text.split())} words, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    build()
