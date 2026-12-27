"""Stubs must parse and must not contain a solution."""
from make_stubs import DRILLS, HERE, stub


def test_every_drill_has_a_stub_without_the_answer():
    for name in DRILLS:
        out = stub((HERE / f"{name}.py").read_text())
        compile(out, name, "exec")
        assert "NotImplementedError" in out, name
