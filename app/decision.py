"""Strict canonical decision model. Extra fields forbidden."""
from pydantic import BaseModel, ConfigDict


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    allowed: bool
    reason: str
    code: str | None = None
    requires_hitl: bool = False
    policy_version: str = "v1"
    correlation_id: str | None = None
    hitl_id: str | None = None
    hitl_status: str | None = None
    mode: str = "enforce"
    shadow_decision: str | None = None


def validate_decision(result: dict) -> dict:
    return Decision(**result).model_dump()
