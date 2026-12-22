from app.contracts import (
    AuthzErrorCode,
    DelegatedScope,
    build_iam_adapter,
    enforce_obo_scope,
    register_iam_adapter,
)


class InMemoryReplayStore:
    def __init__(self) -> None:
        self.seen: set[str] = set()

    def consume_jti(self, jti: str, expires_at_epoch: int) -> bool:
        if jti in self.seen:
            return False
        self.seen.add(jti)
        return True


def _scope(**overrides) -> DelegatedScope:
    base = dict(
        sub="user-123",
        agent_node="refund_agent",
        allowed_tools=["issue_refund"],
        order_id="ord-900",
        max_amount_cents=5000,
        jti="jti-unique-1",
        expires_at_epoch=2_000_000_000,
        requires_hitl=True,
    )
    base.update(overrides)
    return DelegatedScope(**base)


def test_blocks_disallowed_tool_prompt_injection():
    decision = enforce_obo_scope(
        _scope(allowed_tools=["quote_delivery"]),
        tool_name="issue_refund",
        order_id="ord-900",
        amount_cents=1000,
        now_epoch=1_900_000_000,
        hitl_approved=True,
    )
    assert not decision.allowed
    assert decision.code == AuthzErrorCode.TOOL_NOT_ALLOWED


def test_blocks_cross_order_mutation():
    decision = enforce_obo_scope(
        _scope(order_id="ord-900"),
        tool_name="issue_refund",
        order_id="ord-999",
        amount_cents=1000,
        now_epoch=1_900_000_000,
        hitl_approved=True,
    )
    assert not decision.allowed
    assert decision.code == AuthzErrorCode.ORDER_MISMATCH


def test_blocks_amount_above_cap():
    decision = enforce_obo_scope(
        _scope(max_amount_cents=5000),
        tool_name="issue_refund",
        order_id="ord-900",
        amount_cents=5001,
        now_epoch=1_900_000_000,
        hitl_approved=True,
    )
    assert not decision.allowed
    assert decision.code == AuthzErrorCode.AMOUNT_EXCEEDS_CAP


def test_requires_hitl_before_execution():
    decision = enforce_obo_scope(
        _scope(requires_hitl=True),
        tool_name="issue_refund",
        order_id="ord-900",
        amount_cents=2500,
        now_epoch=1_900_000_000,
        hitl_approved=False,
    )
    assert not decision.allowed
    assert decision.code == AuthzErrorCode.HITL_REQUIRED
    assert decision.requires_hitl


def test_single_use_jti_prevents_replay():
    store = InMemoryReplayStore()
    first = enforce_obo_scope(
        _scope(requires_hitl=False),
        tool_name="issue_refund",
        order_id="ord-900",
        amount_cents=2500,
        replay_store=store,
        now_epoch=1_900_000_000,
    )
    second = enforce_obo_scope(
        _scope(requires_hitl=False),
        tool_name="issue_refund",
        order_id="ord-900",
        amount_cents=2500,
        replay_store=store,
        now_epoch=1_900_000_000,
    )
    assert first.allowed
    assert not second.allowed
    assert second.code == AuthzErrorCode.REPLAYED_JTI


def test_iam_registry_fails_closed_on_unknown_provider():
    try:
        build_iam_adapter("does_not_exist")
        assert False, "Expected ValueError"
    except ValueError:
        pass


def test_iam_registry_resolves_registered_adapter():
    class DummyIAM:
        def verify_token(self, token: str):
            raise NotImplementedError

        def mint_delegated_scope(self, *args, **kwargs):
            raise NotImplementedError

    register_iam_adapter("mock_dev", lambda cfg: DummyIAM())
    adapter = build_iam_adapter("mock_dev")
    assert isinstance(adapter, DummyIAM)
