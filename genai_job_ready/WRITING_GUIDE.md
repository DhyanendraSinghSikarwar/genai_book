# Writing guide for the remaining chapters

Decision (26 December 2026): the reader chose to write the whole book fresh, without stopping after each chapter.

## Reader
5 to 6 years in data science and ML, new to building GenAI. Goal: get and pass current industry GenAI jobs. Assume Python and ML.

## Files per chapter: `NN_name/`
- `chapter.md`, `project_PN.md`, `spoken.md` (no code, tables or file paths), `code/` with `README.md` and pinned `requirements.txt`.
- Folders: `01_llm_foundations`, `02_apis_backend`, `03_prompt_context`, `04_embeddings_search`, `07_agents`, `08_frameworks`, `09_mcp_protocols`, `10_fine_tuning`, `11_serving_cost`, `12_llmops`, `13_security`, `14_multimodal`, `15_cloud`, `16_system_design`, `17_career`.
- `05_rag` and `06_evaluation` are done: follow their style and layout. Link to them, do not repeat them.

## Chapter sections
0 chapter plan; 1 business problem with example; 2 theory, basic to advanced, with mermaid diagrams and a words table; 3 step by step; 4 every major variation (what, when, when not, trade-offs, small example); 5 production (architecture, scale, cost, latency, monitoring, security); 6 code; 7 failures and debugging; 8 interview questions (conceptual, coding, system design, scenario) with model answers; 9 exercises and one-page revision; 10 sources with dates and how checked (opened, search only, not opened).

## Project file
Business problem, data source, architecture, milestones, acceptance tests, metrics, hints, stretch goals, mock interview questions, resume bullet template with blanks. No full solution.

## Rules
- Simple English; explain each new term once. Tables and bullets over long text. About 3,000 to 5,000 words per chapter.
- Cover what jobs and interviews ask: `SKILLS.md`, `INTERVIEWS.md`, and the chapter's row in `PLAN.md`.
- `LLM-Engineering-Book/` and `production_llm/` are read-only (the reader's own books). You may copy or adapt content from them that is current and correct: check it first (see `GAPS.md`; verify APIs, model names and numbers, and run copied code). Write new text for anything outdated or missing. Name the reused files in the sources section. Never carry over results you did not reproduce.
- Never invent facts, numbers, sources or results. Every number is from a run, a cited source, or labelled as an example.
- Check library APIs and model names against official docs or the installed package.
- Run every code block. Mark what could not run and why. Report bad or surprising results honestly; do not tune the text to look good.
- One change at a time when comparing. Do not claim more than a small test shows.
- Excerpts in `chapter.md` must match the code files.

## Environment facts
- Python venv with torch 2.16.0 (CPU), transformers 5.27.1, sentence-transformers 6.3.0, anthropic 2.25.0. 4 CPU cores, no GPU.
- Open models come from Hugging Face. `05_rag/code/models.py` gives a small local LLM, embedder and reranker.
- No Anthropic or other paid API key: write that code, check it imports, mark it NOT RUN. Claude model IDs: `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-haiku-5-5`. These reject `temperature`; thinking cannot be disabled on Opus and Sonnet 5.6; use `output_config={"effort": ...}`.
- No cloud accounts: cloud code is NOT RUN.
- Postgres 16 with pgvector 0.8.7 (built from source) and Docker may be available.

## One book (reader request, 26 December 2026)
- The reader wants to read only this book. A chapter must not depend on the two old books: bring the needed content in.
- Cover every tool and technology that job posts or interviews name for the chapter's topic. Each gets: what it is, when to choose it, and a short practical example (run it, or mark NOT RUN). Add a "Tools in this chapter" table.
- At the end, all chapters are assembled into a single `BOOK.md` with one table of contents.
