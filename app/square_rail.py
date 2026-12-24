class SquareSandboxRail:
    def __init__(self, client=None): self.client=client
    def refund(self, amount, order_id):
        if self.client: return self.client.create_refund(amount=amount, order_id=order_id)
        return {"status":"sandbox_mock","provider":"square","amount":amount,"order_id":order_id}
