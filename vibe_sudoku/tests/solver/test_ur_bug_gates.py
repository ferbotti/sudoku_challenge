import os
import importlib

# Compatible import whether project layout is repo/vibe_sudoku or repo/vibe_sudoku/vibe_sudoku
try:
    from vibe_sudoku.solver.solver import verify_techniques_and_score
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.solver import verify_techniques_and_score

try:
    from vibe_sudoku.tests.fixtures.gate_fixtures import FakeOutcome
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.tests.fixtures.gate_fixtures import FakeOutcome

def _reset_env():
    for k in ["VIBE_REQUIRE_UR_HARD", "VIBE_REQUIRE_BUG_HARD", "VIBE_REQUIRE_BUGPLUSONE_EXPERT"]:
        if k in os.environ:
            del os.environ[k]

def test_hard_requires_ur_when_flag_set(monkeypatch):
    _reset_env()
    monkeypatch.setenv("VIBE_REQUIRE_UR_HARD", "1")
    out = FakeOutcome(techniques=["XY-Wing", "Swordfish"], score=800)
    ok, reason = verify_techniques_and_score(out, "Hard", bands={"Hard": (100, 2000)})
    assert ok is False and "unique_rectangle_required" in reason
    out2 = FakeOutcome(techniques=["Unique Rectangle", "XY-Wing"], score=800)
    ok2, _ = verify_techniques_and_score(out2, "Hard", bands={"Hard": (100, 2000)})
    assert ok2 is True

def test_hard_requires_bug_when_flag_set(monkeypatch):
    _reset_env()
    monkeypatch.setenv("VIBE_REQUIRE_BUG_HARD", "1")
    out = FakeOutcome(techniques=["Unique Rectangle"], score=800)
    ok, reason = verify_techniques_and_score(out, "Hard", bands={"Hard": (100, 2000)})
    assert ok is False and "bug_required" in reason
    out2 = FakeOutcome(techniques=["BUG+1"], score=800)
    ok2, _ = verify_techniques_and_score(out2, "Hard", bands={"Hard": (100, 2000)})
    assert ok2 is True

def test_expert_requires_bugplusone_when_flag_set(monkeypatch):
    _reset_env()
    monkeypatch.setenv("VIBE_REQUIRE_BUGPLUSONE_EXPERT", "1")
    out = FakeOutcome(techniques=["Jellyfish"], score=1200)
    ok, reason = verify_techniques_and_score(out, "Expert", bands={"Expert": (100, 3000)})
    assert ok is False and "bugplusone_required" in reason
    out2 = FakeOutcome(techniques=["Jellyfish", "BUG+1"], score=1200)
    ok2, _ = verify_techniques_and_score(out2, "Expert", bands={"Expert": (100, 3000)})
    assert ok2 is True
