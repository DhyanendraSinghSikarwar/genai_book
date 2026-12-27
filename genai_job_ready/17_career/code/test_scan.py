from scan_jobs import count, wanted


def job(title, date="2026-11-01", content="We use agents and &lt;b&gt;evals&lt;/b&gt;"):
    return {"title": title, "first_published": date, "content": content}


def test_filter():
    assert wanted(job("Senior AI Engineer"), "2026-10-01")
    assert not wanted(job("AI Sales Engineer"), "2026-10-01")
    assert not wanted(job("Senior AI Engineer", "2026-01-01"), "2026-10-01")
    assert not wanted(job("Maintenance Engineer"), "2026-10-01")


def test_count():
    result = count([job("x")])
    assert result["agents"] == 1 and result["evaluation"] == 1 and result["MCP"] == 0
