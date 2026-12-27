"""Count what recent AI engineering posts mention on public Greenhouse boards.

Usage: python scan_jobs.py board1 board2 ... [--since 2026-10-01] [--place india]
Keyword counts over the whole post (company blurb included): a rough signal only.
"""
import argparse
import html
import json
import re
import urllib.request

TITLE = r"\b(AI|GenAI|LLM|agentic|agents?)\b"
ROLE = r"engineer|scientist"
NOT_ROLE = r"manager|director|sales|solutions engineer|recruit|writer|marketing"
PLACES = {"india": r"india|bengaluru|bangalore|gurugram|mumbai|pune|hyderabad|chennai|delhi"}
TERMS = {
    "agents": r"\bagent", "production": r"\bproduction", "evaluation": r"\beval",
    "Python": r"\bpython", "RAG or retrieval": r"\bRAG\b|\bretrieval",
    "MCP": r"\bMCP\b|model context protocol", "observability": r"observability|tracing|monitoring",
    "guardrails": r"guardrail|prompt injection", "system design": r"system design|distributed system",
    "LangChain/LangGraph": r"langchain|langgraph",
    "AI coding tools": r"claude code|\bcursor\b|copilot|codex|coding (agent|assistant)",
    "fine-tuning": r"fine[- ]?tun",
}


def fetch(board: str) -> list[dict]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)["jobs"]


def wanted(job: dict, since: str) -> bool:
    title = job["title"]
    return bool(re.search(TITLE, title, re.I) and re.search(ROLE, title, re.I)
                and not re.search(NOT_ROLE, title, re.I)
                and job.get("first_published", "")[:10] >= since)


def body(job: dict) -> str:
    return re.sub(r"<[^>]+>", " ", html.unescape(job["content"]))


def count(posts: list[dict]) -> dict[str, int]:
    return {name: sum(bool(re.search(p, body(j), re.I)) for j in posts) for name, p in TERMS.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boards", nargs="+")
    parser.add_argument("--since", default="2026-10-01")
    parser.add_argument("--place", choices=PLACES)
    args = parser.parse_args()
    posts, used = [], 0
    for board in args.boards:
        try:
            found = [j for j in fetch(board) if wanted(j, args.since)]
        except (OSError, ValueError, KeyError) as err:
            print(f"skipped {board}: {err}")
            continue
        if args.place:
            found = [j for j in found if re.search(PLACES[args.place], j["location"]["name"], re.I)]
            for job in found:
                print(job["first_published"][:10], board, job["title"], job["absolute_url"])
        posts += found
        used += bool(found)
    print(f"{len(posts)} posts on {used} boards, published since {args.since}")
    for name, n in sorted(count(posts).items(), key=lambda kv: -kv[1]):
        print(f"{name:22s}{n:4d}  {100 * n / max(1, len(posts)):3.0f}%")


if __name__ == "__main__":
    main()
