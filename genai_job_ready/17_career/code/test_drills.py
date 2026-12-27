import numpy as np
import pytest

from agent_loop import run_agent
from bm25 import BM25, rrf, tokenize
from bpe import encode, train_bpe
from chunking import fixed_chunks, structured_chunks
from lru import LRUCache
from retry import Retryable, call_with_retry
from stream_parser import SSEParser
from token_bucket import TokenBucket
from topk import cosine_top_k


def test_topk_matches_full_sort():
    rng = np.random.default_rng(0)
    m, q = rng.normal(size=(200, 16)), rng.normal(size=16)
    full = (m @ q) / (np.linalg.norm(m, axis=1) * np.linalg.norm(q))
    assert [i for i, _ in cosine_top_k(q, m, 5)] == list(np.argsort(-full)[:5])


def test_topk_edges():
    m = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 0.0]])
    assert [i for i, _ in cosine_top_k(np.array([1.0, 0.0]), m, 9)] == [1, 2, 0]
    assert cosine_top_k(np.array([1.0, 0.0]), m, 0) == []


DOCS = ["refund policy for damaged items", "refund refund timeline", "office holiday list",
        "how to claim travel expense for a long business trip with many receipts",
        "password reset steps", "laptop repair request"]


def test_bm25_ranks_and_skips_unknown():
    index = BM25(DOCS)
    assert index.search("refund timeline")[0][0] == 1
    assert index.search("zebra") == []


def test_bm25_term_frequency_part_matches_library():
    # For one query term IDF cancels in a ratio, so library variants must agree.
    from rank_bm25 import BM25Okapi
    mine = dict(BM25(DOCS).search("refund"))
    theirs = BM25Okapi([tokenize(d) for d in DOCS], k1=1.5, b=0.75).get_scores(["refund"])
    assert mine[1] / mine[0] == pytest.approx(theirs[1] / theirs[0])


def test_bm25_rare_term_weighs_more():
    index = BM25(["common filler", "rare filler", "common words", "common text"])
    assert index.search("common rare")[0][0] == 1
    assert index.search("common", k=0) == []


def test_bm25_rrf():
    assert rrf([[1, 2, 3], [2, 3, 1]]) == [2, 1, 3]


def test_chunking_fixed_covers_every_word():
    text = " ".join(map(str, range(10)))
    chunks = fixed_chunks(text, size=4, overlap=1)
    assert chunks == ["0 1 2 3", "3 4 5 6", "6 7 8 9"]
    with pytest.raises(ValueError):
        fixed_chunks(text, size=3, overlap=3)


def test_chunking_structured_keeps_order_and_size():
    text = "One two three. Four five.\n\nSix seven eight nine ten eleven twelve.\n\nEnd."
    chunks = structured_chunks(text, max_words=5)
    assert all(len(c.split()) <= 5 for c in chunks)
    assert " ".join(chunks).split() == text.split()


def test_chunking_keeps_whole_sentences():
    text = "One two three. Four five six. Seven eight."
    assert structured_chunks(text, max_words=5) == [
        "One two three.", "Four five six. Seven eight."]


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def flaky(failures, **kw):
    calls = []

    def fn():
        calls.append(1)
        if len(calls) <= failures:
            raise Retryable("429", **kw)
        return len(calls)
    return fn, calls


def test_retry_succeeds_and_honours_retry_after():
    clock = Clock()
    fn, _ = flaky(2, retry_after=3)
    assert call_with_retry(fn, sleep=clock.sleep, clock=clock, rand=lambda: 0.0) == 3
    assert clock.t == 6


def test_retry_backoff_doubles_up_to_the_cap():
    waits = []
    fn, _ = flaky(4)
    call_with_retry(fn, base=1, cap=5, sleep=waits.append, clock=lambda: 0.0, rand=lambda: 1.0)
    assert waits == [1, 2, 4, 5]
    waits.clear()
    fn, _ = flaky(4)
    call_with_retry(fn, base=1, cap=5, sleep=waits.append, clock=lambda: 0.0, rand=lambda: 0.5)
    assert waits == [0.5, 1, 2, 2.5]  # jitter scales the whole wait


def test_retry_gives_up():
    clock = Clock()
    for kwargs, expected_calls in (({"attempts": 3}, 3), ({"deadline": 5}, 1)):
        fn, calls = flaky(99, retry_after=10 if "deadline" in kwargs else None)
        with pytest.raises(Retryable):
            call_with_retry(fn, sleep=clock.sleep, clock=clock, **kwargs)
        assert len(calls) == expected_calls


def test_retry_ignores_other_errors():
    calls = []

    def bad():
        calls.append(1)
        raise KeyError("400")
    with pytest.raises(KeyError):
        call_with_retry(bad)
    assert len(calls) == 1


def test_token_bucket():
    clock = Clock()
    bucket = TokenBucket(10, 2, clock=clock)
    assert bucket.try_acquire(10) == 0
    assert bucket.try_acquire(4) == pytest.approx(2.0)
    clock.sleep(2)
    assert bucket.try_acquire(4) == 0
    clock.sleep(100)
    assert bucket.try_acquire(10) == 0 and bucket.try_acquire(1) > 0  # capped
    for bad in (11, -5):
        with pytest.raises(ValueError):
            bucket.try_acquire(bad)


def scripted(*actions):
    queue = list(actions)
    return lambda messages: queue.pop(0)


def test_agent_loop_recovers_from_errors():
    model = scripted({"tool": "nope"}, {"tool": "div", "args": {"a": 1, "b": 0}},
                     {"tool": "div", "args": {"a": 6, "b": 2}}, {"final": "3"})
    result = run_agent(model, {"div": lambda a, b: a / b}, "q")
    replies = [m["content"] for m in result["messages"] if m["role"] == "tool"]
    assert result["status"] == "done" and result["steps"] == 4
    assert "unknown tool" in replies[0] and "ZeroDivisionError" in replies[1]


def test_agent_loop_stops_loops_and_long_runs():
    same = lambda messages: {"tool": "f", "args": {}}
    assert run_agent(same, {"f": lambda: 1}, "q")["status"] == "loop"
    new = lambda messages: {"tool": "f", "args": {"n": len(messages)}}
    assert run_agent(new, {"f": lambda n: n}, "q", max_steps=3)["status"] == "max_steps"


STREAM = ': ping\r\ndata: {"t": "caf\u00e9"}\r\n\r\nevent: done\ndata: a\ndata: b\n\n'.encode()
EXPECTED = [("message", '{"t": "caf\u00e9"}'), ("done", "a\nb")]


@pytest.mark.parametrize("size", [1, 2, 3, 7, len(STREAM)])
def test_stream_parser_any_split(size):
    parser, events = SSEParser(), []
    for i in range(0, len(STREAM), size):
        events += parser.feed(STREAM[i:i + size])
    assert events == EXPECTED


def test_stream_parser_incomplete_event_is_held():
    assert SSEParser().feed(b"data: half") == []


def test_stream_parser_line_endings():
    assert SSEParser().feed(b"data: a\r\r") == [("message", "a")]  # CR only, at the end
    parser = SSEParser()
    assert parser.feed(b"data: a\r") == []
    assert parser.feed(b"") == []
    assert parser.feed(b"\ndata: b\r\n\r") == [("message", "a\nb")]
    assert parser.feed(b"\nevent:\ndata: c\n\n") == [("message", "c")]


def test_lru():
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.get("a")
    cache.put("c", 3)
    assert cache.get("b") is None and cache.get("a") == 1 and cache.get("c") == 3


def test_lru_update_counts_as_use():
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("a", 10)
    cache.put("c", 3)
    assert cache.get("a") == 10 and cache.get("b") is None


def test_bpe_counts_every_occurrence():
    assert train_bpe("ab ab ab xy xz", merges=1) == [("a", "b")]


def test_bpe():
    rules = train_bpe("low low low lower lowest", merges=2)
    assert encode("low", rules) == ["low"]
    assert encode("slow", rules) == ["s", "low"]
