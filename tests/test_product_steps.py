from app.stripe_rail import StripeSandboxRail
from app.oidc import oidc_config, verify_oidc
import pytest
def test_stripe_sandbox_mock():
    assert StripeSandboxRail().refund("pi_test",500)["status"]=="sandbox_mock"
def test_oidc_requires_config(monkeypatch):
    for k in ["OIDC_ISSUER","OIDC_AUDIENCE","OIDC_JWKS_URL"]: monkeypatch.delenv(k,raising=False)
    assert oidc_config()["issuer"] is None
    with pytest.raises(ValueError): verify_oidc("x")

def test_paypal_mock():
    from app.paypal_rail import PayPalSandboxRail
    assert PayPalSandboxRail().refund(10,"o1")["provider"]=="paypal"

def test_square_mock():
    from app.square_rail import SquareSandboxRail
    assert SquareSandboxRail().refund(10,"o1")["provider"]=="square"
