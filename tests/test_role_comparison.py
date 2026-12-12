import pytest

from app.lol.role_comparison import role_observations


@pytest.fixture
def sample():
    rows = [dict(match_id=f"KR_{i}", included_in_aggregate=True, role=role, win=won,
                 cs_per_min=cs, timeline_status="available", game_duration_seconds=1200)
            for i, (role, won, cs) in enumerate([
                ("TOP", True, 8.71), ("MIDDLE", False, 7.76), ("UTILITY", False, .76),
                ("MIDDLE", False, 7.63), ("MIDDLE", True, 7.56)])]
    rows[1].update(deaths=3, deaths_before_15=2, death_times=["04:46", "05:54", "15:00"])
    return {"matches": rows, "recent_summary": {"games_analyzed": 5}}


def test_role_reversal_and_replay_ignore_excluded_games(sample):
    sample["matches"].insert(0, dict(included_in_aggregate=False, role="MIDDLE", win=True, cs_per_min=50))
    overall, middle, replay = role_observations(sample)
    assert "8.14" in overall and "5.38" in overall
    assert "7.56" in middle and "7.70" in middle and "方向相反" in middle
    assert "KR_1" in replay and "68秒" in replay


@pytest.mark.parametrize("changes", [dict(role="UNKNOWN"), dict(win=1), dict(cs_per_min=None),
                                     dict(match_id="KR_1"), dict(cs_per_min=float("nan"))])
def test_no_partial_or_ambiguous_comparison(sample, changes):
    sample["matches"][0].update(changes)
    assert role_observations(sample) == []


@pytest.mark.parametrize("changes", [dict(timeline_status="unavailable"), dict(deaths_before_15=3),
                                     dict(death_times=["05:11", "04:30", "15:00"])])
def test_incomplete_timeline_preserves_cs_only(sample, changes):
    sample["matches"][1].update(changes)
    assert len(role_observations(sample)) == 2


def test_no_shared_position_does_not_imply_a_lane_gap(sample):
    sample["matches"][-1]["role"] = "TOP"
    overall, limitation = role_observations(sample)
    assert "不能比较" in limitation
    for m in sample["matches"]:
        m["role"] = "TOP"
    assert not role_observations(sample)


def test_same_direction_does_not_report_reversal_or_echo_markup(sample):
    sample['matches'][-1]['cs_per_min'] = 8.2
    sample['matches'][1]['champion_name'] = 'x|y\n# Other heading'
    _, mid, replay = role_observations(sample)
    assert '方向相反' not in mid
    assert '未确认英雄' in replay and 'Other heading' not in replay
