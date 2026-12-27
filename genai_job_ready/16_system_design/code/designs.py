"""Every worked calculation in chapter 16. All inputs are EXAMPLE assumptions except the
list prices and rate limits imported from estimator.py. Some prices are search only."""
import estimator as e
from estimator import Sheet


def framework():
    s = Sheet("framework", "Framework: the six sums")
    s.given("users", 50_000, "Daily active users")
    s.given("each", 20, "Requests per user per day")
    s.given("peak_factor", 3, "Peak rate over the daily average")
    s.given("latency_s", 5, "Average seconds per request")
    s.given("inp", 3_000, "Input tokens per request")
    s.given("out", 400, "Output tokens per request")
    s.calc("per_day", "users * each", "Requests a day")
    s.calc("avg_rps", "per_day / 86400", "Average requests a second")
    s.calc("peak_rps", "avg_rps * peak_factor", "Peak requests a second")
    s.calc("in_flight", "peak_rps * latency_s", "Requests in flight at peak (Little's law)")
    s.calc("itpm", "peak_rps * 60 * inp", "Peak input tokens a minute", ",.0f")
    s.calc("otpm", "peak_rps * 60 * out", "Peak output tokens a minute", ",.0f")
    s.calc("tier", "tier_needed(peak_rps * 60, itpm, otpm)", "Sonnet 5.6 tier by rate limits")
    s.calc("per_req", "llm_usd('claude-sonnet-5-6', inp, out)", "Sonnet 5.6 cost per request", "usd")
    s.calc("month", "per_req * per_day * 30", "Cost per 30-day month", "usd")
    s.calc("tier_spend", "tier_needed(peak_rps * 60, itpm, otpm, month)",
           "Tier once the monthly spend cap counts")
    s.given("serial", 0.999, "Availability of your own service", "pct")
    s.given("vendor", 0.995, "Availability of one model route", "pct")
    s.calc("one", "serial * vendor", "Availability, one route", ".3%")
    s.calc("two", "serial * (1 - (1 - vendor) * (1 - vendor))",
           "Availability, two independent routes", ".3%")
    s.given("acc", 0.90, "Expected pass rate of your evaluation", "pct")
    s.calc("m100", "margin(acc, 100)", "95% margin with 100 cases", "pct")
    s.calc("m400", "margin(acc, 400)", "95% margin with 400 cases", "pct")
    return s


def d01():
    s = Sheet("d01", "Enterprise document Q&A")
    s.given("employees", 20_000, "Employees")
    s.given("active", 0.4, "Share active on a working day", "pct")
    s.given("q", 5, "Questions per active user per day")
    s.given("days", 22, "Working days a month")
    s.given("docs", 2_000_000, "Documents")
    s.given("chunks_per", 8, "Chunks per document")
    s.given("chunk_tok", 500, "Tokens per chunk")
    s.given("dim", 1024, "Embedding dimensions (shortened)")
    s.given("prefix", 2_000, "Cached instruction tokens")
    s.given("fresh", 4_000, "Retrieved text and question tokens")
    s.given("out", 500, "Output tokens (includes thinking)")
    s.given("hit", 0.9, "Prefix cache hit rate", "pct")
    s.given("easy", 0.6, "Share of questions Haiku passes on evaluation", "pct")
    s.given("visible", 0.02, "Share of chunks one user may read", "pct")
    s.given("ef", 40, "HNSW ef_search (pgvector default)")
    s.calc("per_day", "employees * active * q", "Questions a day")
    s.calc("peak_rps", "per_day / (8 * 3600) * 3", "Peak a second (8-hour day, 3x)")
    s.calc("chunks", "docs * chunks_per", "Chunks")
    s.calc("raw_gb", "chunks * dim * 4 / 1e9", "Raw float32 vectors, GB")
    s.calc("int8_gb", "chunks * dim / 1e9", "int8 vectors, GB")
    s.calc("embed", f"chunks * chunk_tok / 1e6 * {e.EMBED_LARGE_PER_M}",
           "Embed the corpus once (list price)", "usd")
    s.calc("sonnet", "prefix_usd('claude-sonnet-5-6', prefix, fresh, out, hit)",
           "Sonnet 5.6 per question", "usd")
    s.calc("haiku", "prefix_usd('claude-haiku-5-5', prefix, fresh, out, hit)",
           "Haiku 5.5 per question", "usd")
    s.calc("all_sonnet", "sonnet * per_day * days", "Month, all Sonnet", "usd")
    s.calc("routed", "(easy * haiku + (1 - easy) * sonnet) * per_day * days",
           "Month, routed", "usd")
    s.calc("itpm", "peak_rps * 60 * (fresh + (1 - hit) * prefix)",
           "Peak input tokens a minute that count to limits", ",.0f")
    s.calc("tier", "tier_needed(peak_rps * 60, itpm, peak_rps * 60 * out, all_sonnet)",
           "Tier if all Sonnet (limits and spend cap)")
    s.calc("rows", "ef * visible", "Rows left if the filter runs after an HNSW walk")
    s.calc("first", "30 + 50 + 80 + 200 + 800",
           "Time to first token, ms: auth, embed, search, rerank, model")
    s.calc("total_s", "first / 1000 + out / 60", "Full answer, s (60 tokens a second)", ".1f")
    return s


def d02():
    s = Sheet("d02", "Customer support agent")
    s.given("conv", 8_000, "Conversations a day")
    s.given("steps", 6, "Model calls per conversation")
    s.given("base", 3_000, "Tokens of instructions, tools and first message")
    s.given("growth", 600, "Tokens added per call")
    s.given("out", 250, "Output tokens per call")
    s.given("resolved", 0.6, "Share resolved without a human", "pct")
    s.given("human", 4.0, "Human cost per ticket", "usd")
    s.given("step_ok", 0.97, "Chance each tool step is right", "pct")
    s.given("refunds", 0.1, "Share of conversations with a refund", "pct")
    s.given("wrong", 0.005, "Wrong refunds among those, without approval", "pct")
    s.given("amount", 40.0, "Average wrong refund", "usd")
    s.calc("tokens", "agent_tokens(base, growth, steps)", "Input tokens per conversation")
    s.calc("plain", "agent_usd('claude-sonnet-5-6', base, growth, out, steps, False)",
           "Cost per conversation, no caching", "usd")
    s.calc("cached", "agent_usd('claude-sonnet-5-6', base, growth, out, steps)",
           "Cost per conversation, history cached", "usd")
    s.calc("month", "cached * conv * 30", "Model cost a month", "usd")
    s.calc("per_resolved", "cached / resolved", "Model cost per resolved conversation", "usd")
    s.calc("saved", "conv * 30 * resolved * human", "Human cost avoided a month", "usd")
    s.calc("chain", "step_ok ** steps", "Chance all steps are right", "pct")
    s.calc("loss", "conv * 30 * refunds * wrong * amount", "Wrong refunds a month", "usd")
    return s


def d03():
    s = Sheet("d03", "Code assistant")
    s.given("devs", 1_000, "Developers")
    s.given("days", 22, "Working days")
    s.given("comps", 150, "Inline completions per developer per day")
    s.given("c_prefix", 1_500, "Completion: cached context tokens")
    s.given("c_fresh", 500, "Completion: fresh tokens")
    s.given("c_out", 40, "Completion: output tokens")
    s.given("hit", 0.8, "Cache hit rate", "pct")
    s.given("tasks", 15, "Agent tasks per developer per day")
    s.given("steps", 20, "Model calls per task")
    s.given("base", 8_000, "Task: starting context tokens")
    s.given("growth", 2_000, "Task: tokens added per call")
    s.given("out", 700, "Task: output tokens per call")
    s.calc("comp", "prefix_usd('claude-haiku-5-5', c_prefix, c_fresh, c_out, hit)",
           "One completion (Haiku 5.5)", "usd")
    s.calc("comp_dev", "comp * comps * days", "Completions per developer per month", "usd")
    s.calc("tokens", "agent_tokens(base, growth, steps)", "Input tokens per agent task")
    s.calc("task", "agent_usd('claude-sonnet-5-6', base, growth, out, steps)",
           "One agent task (Sonnet 5.6, cached)", "usd")
    s.calc("task_dev", "task * tasks * days", "Agent tasks per developer per month", "usd")
    s.calc("month", "(comp_dev + task_dev) * devs", "All developers, month", "usd")
    s.calc("peak_rps", "devs * comps / (8 * 3600) * 3", "Peak completions a second")
    s.calc("ms", "60 + 40 + 250 + c_out / 200 * 1000",
           "Completion ms: network, context, first token, 40 tokens at 200 a second")
    return s


def d04():
    s = Sheet("d04", "Document extraction")
    s.given("pages", 50_000, "Pages a day")
    s.given("per_doc", 3, "Pages per document")
    s.given("ocr", 1.50, "OCR price per 1,000 pages (search only)", "usd")
    s.given("t_in", 2_000, "Text route: input tokens per page")
    s.given("t_out", 400, "Text route: output tokens per page")
    s.given("img", 4_756, "A4 page image tokens at 200 DPI (chapter 14)")
    s.given("v_extra", 1_000, "Image route: instruction tokens")
    s.given("v_out", 600, "Image route: output tokens")
    s.given("escalate", 0.15, "Share of pages escalated to the image route", "pct")
    s.given("review", 0.08, "Share of documents sent to a person", "pct")
    s.given("secs", 90, "Seconds to review one document")
    s.given("hours", 6, "Productive review hours per person per day")
    s.given("wage", 15.0, "Loaded cost per review hour", "usd")
    s.given("field_ok", 0.99, "Accuracy per field", "pct")
    s.given("fields", 20, "Fields per document")
    s.calc("ocr_day", "pages / 1000 * ocr", "OCR a day", "usd")
    s.calc("text_day", "pages * llm_usd('claude-haiku-5-5', t_in, t_out, batch=True)",
           "Haiku 5.5 on the text, batch, a day", "usd")
    s.calc("esc_day", "pages * escalate * llm_usd('claude-sonnet-5-6', img + v_extra, v_out, batch=True)",
           "Sonnet 5.6 on escalated images, batch, a day", "usd")
    s.calc("cascade", "ocr_day + text_day + esc_day", "Cascade, a day", "usd")
    s.calc("all_img", "pages * llm_usd('claude-sonnet-5-6', img + v_extra, v_out, batch=True)",
           "Every page image to Sonnet 5.6, batch, a day", "usd")
    s.calc("reviews", "ceil(pages / per_doc * review)", "Documents reviewed a day")
    s.calc("review_hours", "reviews * secs / 3600", "Review hours a day", ".1f")
    s.calc("people", "ceil(review_hours / hours)", "Reviewers needed")
    s.calc("review_day", "review_hours * wage", "Review cost a day", "usd")
    s.calc("doc_ok", "field_ok ** fields", "Documents with every field right", "pct")
    return s


def d05():
    s = Sheet("d05", "Text-to-SQL analytics")
    s.given("analysts", 300, "Users")
    s.given("q", 10, "Questions per user per day")
    s.given("days", 22, "Working days")
    s.given("tables", 400, "Tables in the warehouse")
    s.given("per_table", 300, "Tokens to describe one table")
    s.given("top", 8, "Tables retrieved per question")
    s.given("prefix", 3_000, "Instructions and example queries (cached)")
    s.given("out", 600, "Output tokens for SQL (includes thinking)")
    s.given("repair", 0.15, "Share of queries retried once after an error", "pct")
    s.given("tb", 0.02, "Terabytes scanned per query")
    s.given("tb_price", 5.0, "Warehouse price per TB scanned", "usd")
    s.given("acc", 0.8, "Expected execution accuracy", "pct")
    s.given("n", 200, "Evaluation questions")
    s.calc("full_schema", "tables * per_table", "Whole schema in tokens")
    s.calc("fresh", "top * per_table + 100", "Retrieved tables and question")
    s.calc("gen", "prefix_usd('claude-sonnet-5-6', prefix, fresh, out, 0.8)",
           "Generate SQL (Sonnet 5.6, 80% hits)", "usd")
    s.calc("summary", "llm_usd('claude-haiku-5-5', 1500, 300)", "Explain the result (Haiku 5.5)", "usd")
    s.calc("llm", "gen * (1 + repair) + summary", "Model cost per question", "usd")
    s.calc("scan", "tb * tb_price", "Warehouse cost per question", "usd")
    s.calc("month", "(llm + scan) * analysts * q * days", "Total a month", "usd")
    s.calc("moe", "margin(acc, n)", "95% margin on the accuracy", "pct")
    return s


def d06():
    s = Sheet("d06", "Meeting summaries")
    s.given("meetings", 5_000, "Meetings a day")
    s.given("minutes", 45, "Average minutes")
    s.given("wpm", 150, "Spoken words a minute")
    s.given("tpw", 1.8, "Tokens per word (1M tokens is about 555k words)")
    s.given("out", 1_200, "Summary tokens")
    s.given("burst", 0.2, "Share of meetings ending in the busiest 10 minutes", "pct")
    s.given("rtf", 0.1, "Transcription time divided by audio time")
    s.calc("tok", "ceil(minutes * wpm * tpw) + 1000", "Transcript plus instructions, tokens")
    s.calc("stt", f"minutes * {e.STT_SPEAKERS_PER_MIN}",
           "Transcribe with speaker labels, per meeting (search only)", "usd")
    s.calc("llm", "llm_usd('claude-sonnet-5-6', tok, out)", "Summarise (Sonnet 5.6), per meeting", "usd")
    s.calc("share", "stt / (stt + llm)", "Share of cost that is speech", "pct")
    s.calc("month", "(stt + llm) * meetings * 22", "Month (22 days)", "usd")
    s.calc("arrive", "meetings * burst / 600", "Meetings a second in the burst")
    s.calc("job_s", "minutes * 60 * rtf", "Seconds to transcribe one meeting")
    s.calc("parallel", "ceil(arrive * job_s)", "Transcriptions running at once")
    return s


def d07():
    s = Sheet("d07", "Voice agent")
    s.given("calls", 10_000, "Calls a day")
    s.given("mins", 4, "Minutes per call")
    s.given("busy", 0.15, "Share of calls in the busiest hour", "pct")
    s.given("talk", 0.4, "Share of the call the agent speaks", "pct")
    s.given("cpm", 750, "Characters per minute of agent speech")
    s.given("turns", 8, "Model calls per call")
    s.given("base", 2_000, "Instructions and tools tokens")
    s.given("growth", 150, "Tokens added per turn")
    s.given("out", 80, "Output tokens per turn")
    s.calc("in_calls", "ceil(calls * busy / 3600 * mins * 60)", "Calls open at once, busy hour")
    s.calc("stt", f"{e.STT_LIVE_PER_MIN}", "Live speech to text, per minute (list price)", "usd")
    s.calc("tts", f"talk * cpm / 1e6 * {e.TTS_PER_M_CHARS}",
           "Text to speech, per minute (search only)", "usd")
    s.calc("llm", "agent_usd('claude-haiku-5-5', base, growth, out, turns) / mins",
           "Haiku 5.5, per minute", "usd")
    s.calc("cascade", "stt + tts + llm", "Cascade, per minute", "usd")
    s.calc("live", f"{e.LIVE_SPEECH_PER_MIN}",
           "Speech-to-speech session, per minute (backend model extra)", "usd")
    s.calc("month", "cascade * mins * calls * 30", "Cascade, month", "usd")
    s.calc("ms", "300 + 150 + 350 + 150 + 100",
           "Reply delay ms: silence wait, final text, first token, first audio, network")
    return s


def d08():
    s = Sheet("d08", "Multi-tenant LLM gateway")
    s.given("per_day", 3_000_000, "Requests a day, 50 tenants")
    s.given("peak_factor", 3, "Peak over average")
    s.given("inp", 1_500, "Input tokens")
    s.given("out", 300, "Output tokens")
    s.given("secs", 5, "Seconds per streamed request")
    s.given("per_pod", 200, "Open streams one gateway pod handles (load test it)")
    s.given("target", 0.6, "Target pod utilisation", "pct")
    s.given("cache_share", 0.5, "Share of input read from prompt cache", "pct")
    s.given("gw", 0.9995, "Gateway availability", ".2%")
    s.given("prov", 0.995, "One provider route availability", ".1%")
    s.given("tenant_share", 0.3, "Largest tenant's share of traffic", "pct")
    s.calc("peak_rps", "per_day / 86400 * peak_factor", "Peak requests a second", ".1f")
    s.calc("itpm", "peak_rps * 60 * inp", "Input tokens a minute, no caching", ",.0f")
    s.calc("itpm_c", "itpm * (1 - cache_share)", "Counted input tokens a minute with caching", ",.0f")
    s.calc("otpm", "peak_rps * 60 * out", "Output tokens a minute", ",.0f")
    s.calc("tier_a", "tier_needed(peak_rps * 60, itpm, otpm)", "Sonnet 5.6 tier, no caching")
    s.calc("tier_b", "tier_needed(peak_rps * 60, itpm_c, otpm)", "Sonnet 5.6 tier, with caching")
    s.calc("month", "per_day * 30 * llm_usd('claude-sonnet-5-6', inp * (1 - cache_share), out, cache_read=inp * cache_share)",
           "Model spend a month if all Sonnet 5.6 (cache writes ignored)", "usd")
    s.calc("tier_c", "tier_needed(peak_rps * 60, itpm_c, otpm, month)",
           "Tier once the monthly spend cap counts")
    s.calc("open_", "ceil(peak_rps * secs)", "Streams open at peak")
    s.calc("pods", "ceil(open_ / (per_pod * target)) + 1", "Gateway pods (one spare)")
    s.calc("tenant_otpm", "otpm * tenant_share", "Largest tenant's output tokens a minute", ",.0f")
    s.calc("one", "gw * prov", "Availability, one route", ".3%")
    s.calc("two", "gw * (1 - (1 - prov) ** 2)", "Availability, two independent routes", ".3%")
    s.calc("down_one", "(1 - one) * 30 * 24 * 60", "Minutes down a month, one route", ".0f")
    s.calc("down_two", "(1 - two) * 30 * 24 * 60", "Minutes down a month, two routes", ".0f")
    return s


def d09():
    s = Sheet("d09", "Content moderation")
    s.given("items", 10_000_000, "Posts a day")
    s.given("to_llm", 0.05, "Share the small classifier is unsure about", "pct")
    s.given("to_human", 0.002, "Share sent to people", "pct")
    s.given("inp", 600, "LLM input tokens (policy and post)")
    s.given("out", 50, "LLM output tokens")
    s.given("secs", 30, "Seconds per human review")
    s.given("hours", 6, "Productive review hours per person per day")
    s.given("prev", 0.005, "Share of posts that break the rules", "pct")
    s.given("recall", 0.9, "Recall", "pct")
    s.given("fpr", 0.01, "False positive rate", "pct")
    s.calc("peak_rps", "items / 86400 * 3", "Peak posts a second (3x)", ".0f")
    s.calc("llm_rps", "peak_rps * to_llm", "Peak LLM calls a second", ".1f")
    s.calc("cascade", "items * to_llm * llm_usd('claude-haiku-5-5', inp, out)",
           "Haiku 5.5 on the unsure share, a day", "usd")
    s.calc("all_llm", "items * llm_usd('claude-haiku-5-5', inp, out)", "Haiku 5.5 on every post, a day", "usd")
    s.calc("reviews", "items * to_human", "Human reviews a day")
    s.calc("people", "ceil(reviews * secs / 3600 / hours)", "Reviewers needed")
    s.calc("flagged", "items * (prev * recall + (1 - prev) * fpr)", "Posts flagged a day")
    s.calc("prec", "precision(prev, recall, fpr)", "Precision of a flag", "pct")
    s.calc("missed", "items * prev * (1 - recall)", "Bad posts missed a day")
    return s


def d10():
    s = Sheet("d10", "Search and recommendation")
    s.given("searches", 20_000_000, "Searches a day")
    s.given("catalogue", 5_000_000, "Catalogue items")
    s.given("dim", 256, "Vector dimensions")
    s.given("miss", 0.3, "Share of queries not in the query cache", "pct")
    s.given("ctr", 0.05, "Baseline click-through rate", "pct")
    s.given("lift", 0.02, "Smallest relative lift worth detecting", "pct")
    s.calc("vec_gb", "catalogue * dim * 4 / 1e9", "Item vectors, GB")
    s.calc("enrich", "catalogue * llm_usd('claude-haiku-5-5', 800, 200, batch=True)",
           "Enrich every item once (Haiku 5.5, batch)", "usd")
    s.calc("rerank", "searches * llm_usd('claude-haiku-5-5', 3000, 300)",
           "LLM rerank on every search, a day", "usd")
    s.calc("understand", "searches * miss * llm_usd('claude-haiku-5-5', 300, 60)",
           "LLM query understanding on misses, a day", "usd")
    s.calc("ms", "20 + 30 + 40 + 30", "Online ms: query vector, ANN, features, ranking model")
    s.calc("arm", "ab_sample(ctr, lift)", "Searches per A/B arm (independent searches assumed)")
    return s


def d11():
    s = Sheet("d11", "Deep research agents")
    s.given("reports", 500, "Reports a day")
    s.given("lead_steps", 6, "Lead agent calls")
    s.given("subs", 5, "Sub-agents per report")
    s.given("steps", 12, "Calls per sub-agent")
    s.given("base", 4_000, "Sub-agent starting tokens")
    s.given("growth", 3_000, "Tokens added per call (search results)")
    s.given("out", 500, "Output tokens per call")
    s.given("call_s", 10, "Seconds per call including tools")
    s.given("searches", 10, "Web searches per sub-agent")
    s.given("single_searches", 15, "Web searches, single agent")
    s.given("search_usd", e.WEB_SEARCH_USD, "Claude web search, per search (list price)", "usd")
    s.calc("lead", "agent_usd('claude-opus-5-6', 5000, 3000, 1500, lead_steps)",
           "Lead agent (Opus 5.6, cached)", "usd")
    s.calc("sub", "agent_usd('claude-sonnet-5-6', base, growth, out, steps)",
           "One sub-agent (Sonnet 5.6, cached)", "usd")
    s.calc("search", "subs * searches * search_usd", "Web search fees per report", "usd")
    s.calc("report", "lead + subs * sub + search", "One report", "usd")
    s.calc("single", "agent_usd('claude-sonnet-5-6', base, growth, out, 20) + single_searches * search_usd",
           "One single agent with 20 calls and its searches, for comparison", "usd")
    s.calc("month", "report * reports * 30", "Month", "usd")
    s.calc("tokens", "agent_tokens(5000, 3000, lead_steps) + subs * agent_tokens(base, growth, steps)",
           "Input tokens per report (all calls)")
    s.calc("parallel_s", "(lead_steps + steps) * call_s", "Seconds, sub-agents in parallel")
    s.calc("serial_s", "(lead_steps + subs * steps) * call_s", "Seconds, one after another")
    return s


def d12():
    s = Sheet("d12", "Evaluation platform")
    s.given("teams", 40, "Teams")
    s.given("nightly", 500, "Cases in the nightly suite per team")
    s.given("prs", 3, "Pull request runs per team per day")
    s.given("smoke", 100, "Cases in the pull request suite")
    s.given("traffic", 2_000_000, "Production requests a day, all teams")
    s.given("sample", 0.01, "Share of production judged", "pct")
    s.given("kb", 8, "Trace size, KB")
    s.given("keep", 30, "Days traces are kept")
    s.calc("case_b", "llm_usd('claude-sonnet-5-6', 6000, 500, batch=True) + llm_usd('claude-sonnet-5-6', 7000, 300, batch=True)",
           "One case, system call plus judge, batch", "usd")
    s.calc("case_s", "case_b * 2", "Same case without batch", "usd")
    s.calc("night", "teams * nightly * case_b * 30", "Nightly suites, month", "usd")
    s.calc("pr", "teams * prs * smoke * case_s * 22", "Pull request suites, month", "usd")
    s.calc("online", "traffic * sample * llm_usd('claude-haiku-5-5', 7000, 300) * 30",
           "Judging sampled traffic (Haiku 5.5), month", "usd")
    s.calc("total", "night + pr + online", "Total a month", "usd")
    s.calc("gb", "traffic * kb * keep / 1e6", "Trace storage, GB")
    s.calc("m100", "margin(0.9, smoke)", "95% margin, 100-case suite at 90% pass", "pct")
    s.calc("m500", "margin(0.9, nightly)", "95% margin, 500-case suite at 90% pass", "pct")
    return s


ALL = [framework, d01, d02, d03, d04, d05, d06, d07, d08, d09, d10, d11, d12]


def sheets():
    return {f.__name__: f() for f in ALL}
