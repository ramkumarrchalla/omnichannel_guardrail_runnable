class PayPalSandboxRail:
    """PayPal sandbox MCP rail adapter; inject client in production, mock locally."""
    def __init__(self, client=None): self.client=client
    def refund(self, amount, order_id):
        if self.client: return self.client.create_refund(amount=amount, order_id=order_id)
        return {"status":"sandbox_mock","provider":"paypal","amount":amount,"order_id":order_id}
