"""Print the calculations, or write them into ../chapter.md.

    python report.py             # print every block
    python report.py d07         # print one block
    python report.py --write     # refresh the blocks in ../chapter.md
"""
import re
import sys
from pathlib import Path

from designs import sheets

CHAPTER = Path(__file__).resolve().parent.parent / "chapter.md"
BLOCK = re.compile(r"(<!-- calc:(\w+) -->\n).*?(<!-- /calc -->)", re.S)


def render(text):
    all_sheets = sheets()
    return BLOCK.sub(lambda m: m[1] + all_sheets[m[2]].markdown() + "\n" + m[3], text)


def main(argv):
    if "--write" in argv:
        CHAPTER.write_text(render(CHAPTER.read_text()))
        print("chapter.md updated")
        return
    for key, sheet in sheets().items():
        if not argv or key in argv:
            print(f"\n## {key}: {sheet.title}\n\n{sheet.markdown()}")


if __name__ == "__main__":
    main(sys.argv[1:])
