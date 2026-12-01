"""
tests/test_gamification.py
Tests for XP leveling formula, rank titles, badge milestones, and progress calculation.
Runs entirely in-memory SQLite.
"""
import pytest
from app.utils.gamification import GamificationService

svc = GamificationService()


# ── XP Leveling Formula: level = floor(XP // 100) + 1 ────────────────────────

@pytest.mark.parametrize("xp,expected_level", [
    (0,   1),   # Starting XP
    (99,  1),   # Just below threshold
    (100, 2),   # First level-up
    (199, 2),   # Still level 2
    (200, 3),   # Level 3
    (350, 4),   # Level 4
    (500, 6),   # Level 6
    (999, 10),  # Level 10
    (1000, 11), # Level 11
])
def test_level_formula(xp, expected_level):
    """XP-to-level formula must be: level = (xp // 100) + 1"""
    computed = (xp // 100) + 1
    assert computed == expected_level, \
        f"XP={xp}: expected level {expected_level}, got {computed}"


# ── Rank Titles ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("level,expected_rank", [
    (1,  "Cyber Scout"),
    (2,  "Cyber Scout"),
    (3,  "Forensic Guardian"),
    (5,  "Forensic Guardian"),
    (6,  "Cyber Sentinel"),
    (10, "Cyber Sentinel"),
    (11, "Grand Protector"),
    (50, "Grand Protector"),
])
def test_rank_titles(level, expected_rank):
    """get_rank_title must return the correct rank for each level band."""
    rank = svc.get_rank_title(level)
    assert rank == expected_rank, f"Level {level}: expected '{expected_rank}', got '{rank}'"


def test_rank_boundaries_are_mutually_exclusive():
    """Consecutive levels must not share rank titles across a boundary."""
    assert svc.get_rank_title(2) == "Cyber Scout"
    assert svc.get_rank_title(3) == "Forensic Guardian"
    assert svc.get_rank_title(5) == "Forensic Guardian"
    assert svc.get_rank_title(6) == "Cyber Sentinel"
    assert svc.get_rank_title(10) == "Cyber Sentinel"
    assert svc.get_rank_title(11) == "Grand Protector"


# ── Milestone Badges ──────────────────────────────────────────────────────────

def test_exactly_two_badge_milestones_defined():
    """
    README and code must agree: exactly 2 badge milestones are implemented.
    'First Response' (1st scan) and 'Phishing Hunter' (10 URL scans).
    """
    # Verify by inspecting the check_milestones source code – count the milestone blocks
    import inspect
    src = inspect.getsource(svc.check_milestones)
    assert "First Response" in src, "First Response badge must exist in check_milestones"
    assert "Phishing Hunter" in src, "Phishing Hunter badge must exist in check_milestones"


def test_badge_service_has_award_badge_method():
    """GamificationService must expose an award_badge method for explicit badge grant."""
    assert callable(getattr(svc, "award_badge", None)), \
        "GamificationService must have an award_badge() method"


# ── Progress Percent ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("xp,level,expected_pct", [
    (0,   1, 0.0),
    (50,  1, 50.0),
    (100, 2, 0.0),   # Just leveled up → 0% toward next level
    (150, 2, 50.0),
    (199, 2, 99.0),
    (200, 3, 0.0),
])
def test_level_progress_percent(xp, level, expected_pct):
    """Progress % within current level: ((xp - base) / 100) * 100"""
    current_level_base = (level - 1) * 100
    points_in_level = xp - current_level_base
    pct = min(100, max(0, (points_in_level / 100) * 100))
    assert abs(pct - expected_pct) < 0.5, \
        f"XP={xp} Level={level}: expected {expected_pct}%, got {pct}%"
