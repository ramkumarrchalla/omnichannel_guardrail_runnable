"""Stripe sandbox rail adapter. No live keys in repo; inject client in production."""
class StripeSandboxRail:
    def __init__(self, client=None): self.client=client
    def refund(self, payment_intent, amount_cents):
        if self.client is None:
            return {"status":"sandbox_mock","payment_intent":payment_intent,"amount_cents":amount_cents}
        return self.client.Refund.create(payment_intent=payment_intent, amount=amount_cents)
