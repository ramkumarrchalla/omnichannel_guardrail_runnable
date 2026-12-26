"""Config-driven request/response maps, validated allowlists only."""
import json
from pathlib import Path
from app.mappers import _tool, _status

_PATH = Path(__file__).resolve().parents[1] / "config" / "maps.json"
REQ_SOURCES = {"sub", "tool", "order_id", "amount_dollars", "amount_cents"}
RESP_SOURCES = {"status", "reason", "correlation_id", "code",
                "policy_version", "hitl_id"}


def load_maps():
    return json.loads(_PATH.read_text())


def validate_config(cfg):
    for name, spec in cfg.items():
        req, resp = spec.get("request", {}), spec.get("response", {})
        if set(req) - REQ_SOURCES:
            raise ValueError(f"{name}: unknown request fields {set(req)-REQ_SOURCES}")
        if not {"sub", "tool", "order_id"} <= set(req):
            raise ValueError(f"{name}: sub/tool/order_id mapping required")
        if not ({"amount_dollars", "amount_cents"} & set(req)):
            raise ValueError(f"{name}: amount mapping required")
        if set(resp.values()) - RESP_SOURCES:
            raise ValueError(f"{name}: unknown response sources")


def map_configured(name, payload, *, tenant_id, jti, expires_at_epoch):
    cfg = load_maps(); validate_config(cfg)
    if name not in cfg:
        raise ValueError(f"unknown config mapper {name!r}")
    req = cfg[name]["request"]
    vals = {}
    for canon, field in req.items():
        if payload.get(field) is None:
            raise ValueError(f"missing {field}")
        vals[canon] = payload[field]
    amount = (int(vals["amount_cents"]) if "amount_cents" in vals
              else int(round(float(vals["amount_dollars"]) * 100)))
    tool = _tool(vals["tool"])
    return {"sub": str(vals["sub"]), "tenant_id": tenant_id,
            "tool_name": tool, "allowed_tools": [tool],
            "order_id": str(vals["order_id"]),
            "scope_order_id": str(vals["order_id"]),
            "amount_cents": amount, "max_amount_cents": 1000,
            "jti": jti, "expires_at_epoch": expires_at_epoch}


def response_configured(name, result):
    cfg = load_maps(); validate_config(cfg)
    if name not in cfg:
        raise ValueError(f"unknown config mapper {name!r}")
    src = {**result, "status": _status(result)}
    return {out: src.get(field)
            for out, field in cfg[name]["response"].items()}
