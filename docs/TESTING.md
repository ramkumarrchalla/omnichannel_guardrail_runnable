# Testing

## Unit + eval tests
PowerShell:
```powershell
cd C:\projects\e-commerce\omnichannel_guardrail_runnable
git pull
pip install -r requirements.txt
pytest -q
python evals\run_eval.py
```

cmd:
```bat
cd C:\projects\e-commerce\omnichannel_guardrail_runnable
git pull
pip install -r requirements.txt
pytest -q
python evals\run_eval.py
```

## OpenAPI manual test
```powershell
uvicorn app.server:app --reload
```
Open http://127.0.0.1:8000/docs
1. Expand POST /v1/guardrail/evaluate
2. Click Try it out (fields editable only after this)
3. Leave authorization blank for local test, or paste Bearer token
4. Edit JSON body, click Execute

Allow sample:
```json
{"sub":"u1","jti":"j1","expires_at_epoch":2000000000,"tenant_id":"tenant-a","amount_cents":500}
```
Expected: allowed true

Block sample: amount_cents 5000
Expected: allowed false, code AMOUNT_EXCEEDS_CAP

HITL sample: requires_hitl true, hitl_approved false
Expected: allowed false, requires_hitl true

## CI
GitHub Actions runs pytest on push/PR. README badge shows passing/failing.
