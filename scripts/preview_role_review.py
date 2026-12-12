"""Replay a sealed observed review offline. Never issue requests or edit run files."""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

from app.agent.context import ContextSection, ContextTrust
from app.agent.loop import _to_tool_spec
from app.evaluation.glm53_bounded_revision_budget_reachability import estimate_runtime_request_input_ceiling as ceiling
from app.lol.role_comparison import role_observations
from app.product import player_wording_worker as worker, sol_chat_contract as chat
from app.product.player_wording_contract import WORDING
from app.product.review_purpose import POSITION_POLICY, ProductContextBuilder, purpose_policy
from app.runtime.sol_session_receipts import request_from_raw
from scripts.verify_player_wording_compile import compile_archive


PLAYER_COPY = (
    '中文短句。开头先点一场值得回看的对局，有时间就标明，给一个能用回放核对的问题，不猜原因。'
    '混合位置先比同位置；方向相反或无法比就说清，别拿总均值诊断个人。'
    '保留数字、条件、用途及[K编号]，用中文解释出处、样本和版本差别，不抄文件名、语言代码或内部标签。'
    '限制就近说一次。双审不强求外号或口吻。'
)


class PreviewBuilder(ProductContextBuilder):
    def _build_recent_form_sections(self, execution, typed_input):
        sections = super()._build_recent_form_sections(execution, typed_input)
        notes = role_observations(typed_input.player_summary)
        if not notes:
            return sections
        return (*sections, ContextSection('facts:role_check', ContextTrust.DETERMINISTIC_FACTS,
                'summary:matches', '\n'.join(notes), True, 785))

    def _select_sections(self, sections, max_context_tokens):
        purpose, = [s for s in sections if s.section_id == 'product:task_purpose']
        policy, = [s for s in sections if s.section_id == 'candidate:policy_addendum']
        if (not all(s.required and s.trust == ContextTrust.INTERNAL_POLICY for s in (purpose, policy))
                or purpose.content != purpose_policy('observed') or policy.content != worker.CONTRACT.context_policy
                or policy.content.count(POSITION_POLICY) != 1 or not policy.content.endswith(WORDING)
                or policy.content.count('可selected_sample并通过') != 1):
            raise ValueError('unexpected generation or purpose contract')
        # Keep the separate server-bound purpose rule verbatim. Change no review policy.
        text = policy.content.removesuffix(WORDING).replace(POSITION_POLICY, '').replace(
            '可selected_sample并通过', '可按本次样本通过') + PLAYER_COPY
        updated = tuple(replace(s, content=text) if s is policy else s for s in sections)
        return super()._select_sections(updated, max_context_tokens)


def preview(root):
    if not __debug__:
        raise RuntimeError('replay requires verification assertions')
    transport = root / '.continuation/transport' / root.name
    old, current, candidate, registry = compile_archive(root, candidate_builder=PreviewBuilder(
        coach_contract=worker.CONTRACT, purpose='observed', compact_json=True))
    requests = sorted((transport / 'generation').glob('request-*.json'))
    if len(requests) not in (2, 3):
        raise ValueError('expected two or three archived generation turns')
    first = request_from_raw(requests[0].read_bytes())
    baseline, = [c for c in (current, old) if first.messages[:len(c.messages)] == c.messages]
    facts = json.loads(candidate.messages[1].content)['sections']
    assert [s for s in facts if s['section_id'] != 'facts:role_check'] == json.loads(
        baseline.messages[1].content)['sections']
    note, = [s for s in facts if s['section_id'] == 'facts:role_check']
    assert not note['instructional'] and note['trust'] == 'deterministic_facts'
    assert candidate.allowed_tools == baseline.allowed_tools
    metrics = []
    known = 0
    for i, path in enumerate(requests, 1):
        req = request_from_raw(path.read_bytes())
        length = len(baseline.messages)
        assert req.messages[:length] == baseline.messages
        assert req.tools == tuple(_to_tool_spec(registry.get(t)) for t in baseline.allowed_tools)
        assert all(req.metadata[k] == v for k, v in json.loads(json.dumps(dict(baseline.metadata))).items())
        trial = replace(req, messages=(*candidate.messages, *req.messages[length:]),
                        metadata={**req.metadata, **candidate.metadata})
        row = measure(transport, i, req, trial)
        row['historical_margin'] = 401920 - (known + row['after'] + trial.max_tokens + 4 * (64000 + 16384))
        assert row['historical_margin'] >= 0
        receipt = json.loads((transport / f'call-result-{i:03}.json').read_bytes())
        assert receipt['state'] == 'complete' and receipt['request_sha256'] == row['original_sha256']
        known += receipt['input_tokens'] + receipt['output_tokens']
        metrics.append(row)
    report = (root / 'output/final_report.md').read_bytes()
    for i, (stage, duty) in enumerate([('initial', 'facts'), ('initial', 'completion'),
                                       ('fresh', 'facts'), ('fresh', 'completion')], len(requests) + 1):
        saved = json.loads((transport / f'review/call-{i:03}/validation-context.json').read_bytes())
        assert (saved['stage'], saved['duty']) == (stage, duty)
        if stage == 'fresh':
            assert saved['report'].encode() == report
        req = chat.make_request(chat.restore_context(saved), duty, stage)
        req = replace(req, metadata={**req.metadata, 'coach_budget_contract': 'coach-bounded-review-v2'})
        metrics.append(measure(transport, i, req, req))
    return dict(run=root.name, report_sha256=sha256(report).hexdigest(), requests=metrics,
                observations=note['content'].splitlines(), mode='offline_observed_prefix_only', model_calls=0)


def measure(transport, i, req, trial):
    receipt = json.loads((transport / f'call-{i:03}.json').read_bytes())
    assert sha256(chat.request_bytes(req)).hexdigest() == receipt['request_sha256']
    raw = chat.request_bytes(trial)
    return dict(ordinal=i, before=ceiling(req), after=ceiling(trial), output=trial.max_tokens,
                bytes=len(raw), original_sha256=receipt['request_sha256'], sha256=sha256(raw).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('roots', type=Path, nargs='+')
    print(json.dumps([preview(root) for root in parser.parse_args().roots], ensure_ascii=True, indent=2))
