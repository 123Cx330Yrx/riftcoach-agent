"""Opt-in observed reviews: derive same-role facts only for generation."""
from hashlib import sha256
import sys

from app.agent.context import ContextSection, ContextTrust
from app.lol.role_comparison import role_observations
from app.product import player_wording_worker as previous, sol_chat_contract as chat
from app.product.player_wording_contract import WORDING
from app.product.review_purpose import POSITION_POLICY, ProductContextBuilder
from app.product.sol_chat_contract import (
    VERSION, ROOT, legacy, CONTEXT, RESPONSE_MODE, REVIEW_TRANSPORT, REVIEW_THINKING_PROFILE,
    PROVIDER, MODEL, PROFILE, REVIEW_PROVIDER, REVIEW_MODEL, REVIEW_PROFILE, FRESH_REVIEW_RESERVATION,
    make_request, restore_context, validate_business, role_for_request, request_identity, request_bytes, request_sha,
)
from app.tasks.continuation import WORKER_SOL_OBSERVED_PROFILE as WORKER_PROFILE

ASSETS = ROOT / 'examples/runtime_profiles/sol_product_observed_role_v1'
PLAYER_COPY = (
    '中文短句。开头先点一场值得回看的对局，有时间就标明，给一个能用回放核对的问题，不猜原因。'
    '混合位置先比同位置；方向相反或无法比就说清，别拿总均值诊断个人。'
    '保留数字、条件、用途及[K编号]，用中文解释出处、样本和版本差别，不抄文件名、语言代码或内部标签。'
    '限制就近说一次。双审不强求外号或口吻。'
)


class ObservedRoleContract(chat.ChatProductContract):
    @property
    def context_policy(self):
        policy = previous.CONTRACT.context_policy
        if (policy.count(POSITION_POLICY) != 1 or not policy.endswith(WORDING)
                or policy.count('可selected_sample并通过') != 1):
            raise ValueError('observed_role_parent_policy_mismatch')
        # ProductContextBuilder supplies the complete policy with the trusted purpose.
        return policy.removesuffix(WORDING).replace(POSITION_POLICY, '').replace(
            '可selected_sample并通过', '可按本次样本通过') + PLAYER_COPY

    def descriptor(self):
        return {**super().descriptor(), 'generation_wording': WORKER_PROFILE,
                'required_purpose': 'observed', 'review_contract_version': chat.CONTRACT.version}

    def require_provider(self, provider):
        from app.evaluation.sol_natural_contract import SolNaturalContract
        from app.runtime.observed_provider import ObservedLLMProvider
        SolNaturalContract.require_provider(self, provider)
        selected = provider._delegate if isinstance(provider, ObservedLLMProvider) else provider
        if getattr(selected, 'contract_module', None) is not sys.modules[__name__]:
            raise ValueError('observed_role_provider_binding')


CONTRACT = ObservedRoleContract(version='1.7.12')


class ObservedRoleContextBuilder(ProductContextBuilder):
    def __init__(self, *, purpose, coach_contract, **kwargs):
        if purpose != 'observed' or coach_contract is not CONTRACT:
            raise ValueError('observed_role_context_binding')
        super().__init__(purpose=purpose, coach_contract=coach_contract, **kwargs)

    def _build_recent_form_sections(self, execution, typed_input):
        sections = super()._build_recent_form_sections(execution, typed_input)
        notes = role_observations(typed_input.player_summary)
        if not notes:
            return sections
        return (*sections, ContextSection('facts:role_check', ContextTrust.DETERMINISTIC_FACTS,
                'summary:matches', '\n'.join(notes), True, 785))


def component_fingerprints(skill):
    from app.evaluation.prompt_context_identity import ComponentFingerprint
    rows = {r.component_id: r for r in previous.component_fingerprints(skill)}
    rows['generation_policy'] = rows['generation_policy'].model_copy(update={
        'sha256': sha256(CONTRACT.context_policy.encode()).hexdigest()})
    for path in ('app/product/observed_role_worker.py', 'app/lol/role_comparison.py'):
        key = path.replace('/', '.').removesuffix('.py')
        rows[key] = ComponentFingerprint(component_id=key, source=path,
            sha256=sha256((ROOT / path).read_text(encoding='utf-8').encode()).hexdigest())
    return tuple(rows.values())
