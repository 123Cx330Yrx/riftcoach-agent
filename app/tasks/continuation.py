"""Body-free continuation contract for an explicitly selected Worker profile.

Session checkpoints are separate from lease checkpoints: execution_started is
never reclassified as safe_to_replay. No credential or model body enters SQL.
"""
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


WORKER_SOL_PROFILE = "sol-dual-development-v1"
WORKER_SOL_PRODUCT_PROFILE = "sol-dual-product-v1"
WORKER_SOL_CHAT_PRODUCT_PROFILE = "sol-dual-product-chat-v1"
WORKER_SOL_WORDING_PROFILE = "sol-dual-product-wording-v2"
WORKER_SOL_OBSERVED_PROFILE = "sol-dual-product-observed-role-v1"
PRODUCT_WORKER_PROFILES = frozenset({WORKER_SOL_PRODUCT_PROFILE, WORKER_SOL_CHAT_PRODUCT_PROFILE,
                                     WORKER_SOL_WORDING_PROFILE, WORKER_SOL_OBSERVED_PROFILE})
SOL_WORKER_PROFILES = PRODUCT_WORKER_PROFILES | {WORKER_SOL_PROFILE}


def contract_for_worker_profile(profile):
    from app.evaluation import sol_review_contract
    from app.product import sol_contract, sol_chat_contract
    if profile == WORKER_SOL_OBSERVED_PROFILE:
        from app.product import observed_role_worker
        return observed_role_worker
    if profile == WORKER_SOL_WORDING_PROFILE:
        from app.product import player_wording_worker
        return player_wording_worker
    if profile == WORKER_SOL_PROFILE:
        return sol_review_contract
    if profile == WORKER_SOL_PRODUCT_PROFILE:
        return sol_contract
    if profile == WORKER_SOL_CHAT_PRODUCT_PROFILE:
        return sol_chat_contract
    raise ContinuationError("continuation_profile_unavailable")


def product_contracts():
    return tuple(contract_for_worker_profile(profile) for profile in sorted(PRODUCT_WORKER_PROFILES))


class ContinuationError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class ResumeContinuation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    checkpoint_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manual_retry: bool = False


class SessionAccounting(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scope: Literal["cumulative_session"] = "cumulative_session"
    requests_reserved: int = Field(ge=0)
    requests_observed: int = Field(ge=0)
    known_tokens: int = Field(ge=0)
    unknown_token_reservation: int = Field(ge=0)
    retries: int = Field(ge=0)
    unresolved_intents: int = Field(ge=0)


@dataclass(frozen=True)
class TaskExecutionPause:
    run_id: str
    reason: str
