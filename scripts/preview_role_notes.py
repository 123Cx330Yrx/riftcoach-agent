"""Print a local, deterministic reading aid for a mixed-position summary."""
import argparse
import json
from pathlib import Path

from app.lol.role_comparison import POSITIONS, champion_label, compare_roles
from app.lol.summary_schema import validate_summary_document


def render_notes(summary):
    validate_summary_document(summary)
    comparison = compare_roles(summary)
    if not comparison:
        return '本次没有可核对的混合位置胜负对照。请检查样本数量、位置和补刀数据。'
    lines = ['# 观摩笔记：按位置看补刀', '', '本地统计预览 · 仅限本次样本', '']
    if comparison.replay:
        lines.extend(['## 先回看这段', '', comparison.replay, '',
                      '回放里，第一次阵亡后兵线停在哪里？第二次交手前，哪些对手已经露头？'
                      '时间线能定位这两次阵亡，原因还得看回放。', ''])
    lines.extend(['## 输赢两组能直接比吗？', '', *comparison.notes, '',
                  '不同位置承担的任务不同。只看这些均值，不能认定补刀是输赢的原因。', '',
                  '| 英雄 | 位置 | 结果 | 每分钟补刀 | 对局 |', '|---|---|---|---:|---|'])
    for m in summary['matches']:
        if m['included_in_aggregate']:
            champion = champion_label(m)
            match = m['match_id']
            outcome = '胜' if m['win'] else '负'
            lines.append(f"| {champion} | {POSITIONS[m['role']]} | {outcome} | {m['cs_per_min']:.2f} | {match} |")
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('summary', type=Path)
    print(render_notes(json.loads(parser.parse_args().summary.read_bytes())))
