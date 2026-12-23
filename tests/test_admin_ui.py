from fastapi.testclient import TestClient
from app.server import app
def test_admin_hitl_page():
    r=TestClient(app).get("/admin/hitl")
    assert r.status_code==200 and "HITL Queue" in r.text and "/v1/hitl/queue" in r.text
