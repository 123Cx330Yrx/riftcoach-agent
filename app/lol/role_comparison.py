"""Player-facing observations from included, comparable games only."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import math
import re


POSITIONS = {"TOP": "上单", "JUNGLE": "打野", "MIDDLE": "中单", "BOTTOM": "下路", "UTILITY": "辅助"}


def champion_label(row):
    name = row.get('champion_name')
    if isinstance(name, str) and re.fullmatch(r"[\w· .'-]{1,64}", name) and name.strip():
        return name.strip()
    return '未确认英雄'


def _means(rows):
    groups = [[], []]
    for row in rows:
        value = row.get("cs_per_min")
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            return None
        groups[int(row["win"])].append(Decimal(str(value)))
    if not all(groups):
        return None
    # Match aggregate_recent_matches: average published rates, round once.
    return tuple((sum(g) / len(g)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                 for g in reversed(groups))


def _early_pair(row):
    times = row.get("death_times")
    if (row.get("timeline_status") != "available" or row.get("timeline_available") is False
            or not isinstance(times, list) or not times or len(times) != row.get("deaths")):
        return None
    if not all(isinstance(t, str) and re.fullmatch(r"[0-9]{2,3}:[0-5][0-9]", t) for t in times):
        return None
    seconds = [int(t[:-3]) * 60 + int(t[-2:]) for t in times]
    duration = row.get("game_duration_seconds")
    if (type(duration) not in (int, float) or not math.isfinite(duration)
            or seconds != sorted(set(seconds)) or seconds[-1] > duration):
        return None
    early = sum(t < 900 for t in seconds)
    if early < 2 or early != row.get("deaths_before_15"):
        return None
    return times[0], times[1], seconds[1] - seconds[0]


@dataclass(frozen=True)
class RoleComparison:
    notes: tuple[str, ...]
    replay: str | None = None


def compare_roles(summary) -> RoleComparison | None:
    """Compare mixed and within-role CS; use the first comparable loss as a replay example."""
    matches = summary["matches"]
    if any(type(m.get("included_in_aggregate")) is not bool for m in matches):
        return None
    rows = [m for m in matches if m["included_in_aggregate"]]
    if (len(rows) != summary["recent_summary"].get("games_analyzed")
            or any(not isinstance(m.get("match_id"), str) or not re.fullmatch(r'[A-Za-z0-9_-]+', m['match_id']) for m in rows)
            or len({m["match_id"] for m in rows}) != len(rows)
            or any(m.get("role") not in POSITIONS or type(m.get("win")) is not bool for m in rows)):
        return None
    roles = {m["role"] for m in rows}
    if len(roles) < 2:
        return None
    overall = _means(rows)
    if not overall:
        return None
    win, loss = overall
    notes = [f"{len(rows)}场混合位置，每分钟补刀均值：胜局{win}，负局{loss}。"]
    replay = None
    for role, label in POSITIONS.items():
        group = [m for m in rows if m["role"] == role]
        means = _means(group)
        if not means:
            continue
        w, l = means
        wins = sum(m["win"] for m in group)
        contrast = "与混合统计方向相反。" if (w - l) * (win - loss) < 0 else ""
        notes.append(f"只看{label}，赢的{wins}场平均每分钟{w}刀，输的{len(group)-wins}场为{l}刀。{contrast}")
        if replay is None:
            for row in group:
                if not row["win"] and (pair := _early_pair(row)):
                    start, end, interval = pair
                    name = champion_label(row)
                    replay = f"{name}负局（{row['match_id']}）前两次阵亡在{start}和{end}，相隔{interval}秒。"
                    break
    if len(notes) == 1:
        notes.append("没有同一位置既有胜局又有负局，不能比较同位置输赢。")
    return RoleComparison(tuple(notes), replay)


def role_observations(summary):
    comparison = compare_roles(summary)
    if comparison is None:
        return []
    return [*comparison.notes, comparison.replay] if comparison.replay else list(comparison.notes)
