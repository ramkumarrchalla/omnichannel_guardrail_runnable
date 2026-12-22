from app.policy import get_policy, policy_check
def test_policy_cap_hitl_tool():
    p=get_policy("tenant-a")
    assert policy_check(p,"issue_refund",100) is None
    assert policy_check(p,"issue_refund",600)["requires_hitl"]
    assert policy_check(p,"issue_refund",5000)["code"]=="AMOUNT_EXCEEDS_CAP"
    assert policy_check(p,"payout",100)["code"]=="TOOL_NOT_ALLOWED"
