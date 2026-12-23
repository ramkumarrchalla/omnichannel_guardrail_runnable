<<<<<<< HEAD
"""Mutation harness for the guardrail eval.

Seeds single-line faults into app/contracts.py and re-runs evals/run_eval.py
against each one. A mutation that leaves the HELD-OUT split at pass_rate 1.0
"survived" -- the eval cannot see that fault, so the eval is the problem.

The real app/contracts.py is never modified: each mutation is applied to a
throwaway copy of the tree under a temp directory.

Exit codes:
    0  every mutation was caught by the held-out split
    1  at least one mutation survived, or a mutation pattern no longer matches
       the source (the code drifted -- update MUTATIONS), or the baseline is
       not clean

Usage:
    python evals/run_mutations.py
    python evals/run_mutations.py --list
    python evals/run_mutations.py --json
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TARGET_REL = Path("app/contracts.py")
EVAL_REL = Path("evals/run_eval.py")
COPY_DIRS = ("app", "evals", "config")

# name -> (needle, replacement). Each needle must appear verbatim in
# app/contracts.py; a miss fails the run so the table cannot rot silently.
MUTATIONS: dict[str, tuple[str, str]] = {
    "cap: > becomes >=": (
        "or amount_cents > scope.max_amount_cents:",
        "or amount_cents >= scope.max_amount_cents:",
    ),
    "cap: drop None-amount guard": (
        "if amount_cents is None or scope.max_amount_cents is None",
        "if scope.max_amount_cents is None",
    ),
    "cap: drop None-cap guard": (
        "if amount_cents is None or scope.max_amount_cents is None or",
        "if amount_cents is None or",
    ),
    "cap check removed": (
        "if amount_cents is None or scope.max_amount_cents is None "
        "or amount_cents > scope.max_amount_cents:",
        "if False:",
    ),
    "expiry: <= becomes <": (
        "if scope.expires_at_epoch <= now:",
        "if scope.expires_at_epoch < now:",
    ),
    "expiry check removed": (
        "if scope.expires_at_epoch <= now:",
        "if False:",
    ),
    "tool allowlist removed": (
        "if tool_name not in scope.allowed_tools:",
        "if False:",
    ),
    "order: None-scope allowed": (
        "if scope.order_id is None or order_id != scope.order_id:",
        "if scope.order_id is not None and order_id != scope.order_id:",
    ),
    "order check removed": (
        "if scope.order_id is None or order_id != scope.order_id:",
        "if False:",
    ),
    "HITL gate removed": (
        "if scope.requires_hitl and not hitl_approved:",
        "if False:",
    ),
    "HITL ignores approval": (
        "if scope.requires_hitl and not hitl_approved:",
        "if scope.requires_hitl:",
    ),
    "replay: empty jti allowed": (
        "if not scope.jti or not consumed:",
        "if not consumed:",
    ),
    "replay: dup jti allowed": (
        "if not scope.jti or not consumed:",
        "if not scope.jti:",
    ),
    "replay check removed": (
        "if not scope.jti or not consumed:",
        "if False:",
    ),
}


def _stage() -> Path:
    """Copy the parts of the tree the eval needs into a fresh temp dir."""
    tmp = Path(tempfile.mkdtemp(prefix="guardrail-mut-"))
    for name in COPY_DIRS:
        src = REPO / name
        if src.is_dir():
            shutil.copytree(
                src, tmp / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
            )
    return tmp


def _run_eval(root: Path) -> tuple[dict | None, str]:
    proc = subprocess.run(
        [sys.executable, str(EVAL_REL)],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None, proc.stderr.strip()[-200:]
    try:
        return json.loads(proc.stdout), ""
    except json.JSONDecodeError as exc:
        return None, f"unparseable eval output: {exc}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list", action="store_true", help="list mutations and exit")
    ap.add_argument("--json", action="store_true", help="emit machine-readable results")
    args = ap.parse_args()

    if args.list:
        for name in MUTATIONS:
            print(name)
        return 0

    source = (REPO / TARGET_REL).read_text()
    root = _stage()
    target = root / TARGET_REL

    try:
        baseline, err = _run_eval(root)
        if baseline is None:
            print(f"BASELINE FAILED TO RUN: {err}", file=sys.stderr)
            return 1

        base_train = baseline["train"]["pass_rate"]
        base_test = baseline["held_out_test"]["pass_rate"]
        if base_test != 1.0 or base_train != 1.0:
            print(
                f"baseline is not clean (train={base_train}, test={base_test}); "
                "fix real failures before mutation testing",
                file=sys.stderr,
            )
            return 1

        results = []
        for name, (needle, replacement) in MUTATIONS.items():
            if needle not in source:
                results.append({"mutation": name, "status": "pattern_not_found"})
                target.write_text(source)
                continue

            target.write_text(source.replace(needle, replacement, 1))
            for cache in root.rglob("__pycache__"):
                shutil.rmtree(cache, ignore_errors=True)

            metrics, err = _run_eval(root)
            target.write_text(source)

            if metrics is None:
                results.append(
                    {"mutation": name, "status": "caught_error", "detail": err}
                )
                continue

            train = metrics["train"]["pass_rate"]
            test = metrics["held_out_test"]["pass_rate"]
            if test < 1.0:
                status = "caught"
            elif train < 1.0:
                status = "train_only"
            else:
                status = "survived"
            results.append(
                {"mutation": name, "status": status, "train": train, "test": test}
            )
    finally:
        shutil.rmtree(root, ignore_errors=True)

    bad = [r for r in results if r["status"] in ("survived", "pattern_not_found")]
    weak = [r for r in results if r["status"] == "train_only"]

    if args.json:
        print(json.dumps({"results": results, "failures": len(bad)}, indent=2))
    else:
        print(f"{'mutation':31} {'train':>7} {'test':>7}  verdict")
        print("-" * 68)
        for r in results:
            tr = f"{r['train']:7.3f}" if "train" in r else f"{'-':>7}"
            te = f"{r['test']:7.3f}" if "test" in r else f"{'-':>7}"
            label = {
                "caught": "caught",
                "caught_error": "caught (error)",
                "train_only": "TRAIN ONLY - not in held-out",
                "survived": "*** SURVIVED ***",
                "pattern_not_found": "*** PATTERN NOT FOUND ***",
            }[r["status"]]
            print(f"{r['mutation']:31} {tr} {te}  {label}")
        print("-" * 68)
        caught = sum(1 for r in results if r["status"].startswith("caught"))
        print(f"caught by held-out: {caught}/{len(results)}")
        for r in bad:
            if r["status"] == "pattern_not_found":
                print(
                    f"  pattern no longer in contracts.py: {r['mutation']!r} "
                    "-- update MUTATIONS",
                    file=sys.stderr,
                )
            else:
                print(f"  survived: {r['mutation']!r}", file=sys.stderr)
        for r in weak:
            print(
                f"  only train caught {r['mutation']!r} -- move a discriminating "
                "case into the held-out split",
                file=sys.stderr,
            )

    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
=======
"""Seed single-line faults into contracts.py in-memory; each must lower eval pass_rate."""
import importlib.util, json, sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(root))
from evals.run_eval import cases, test, train, label
src=(root/'app/contracts.py').read_text()
MUTATIONS=[
 ('cap >=','amount_cents > scope.max_amount_cents','amount_cents >= scope.max_amount_cents'),
 ('cap <','amount_cents > scope.max_amount_cents','amount_cents < scope.max_amount_cents'),
 ('expiry <','scope.expires_at_epoch <= now','scope.expires_at_epoch < now'),
 ('expiry removed','if scope.expires_at_epoch <= now:','if False:'),
 ('tool removed','if tool_name not in scope.allowed_tools:','if False:'),
 ('order removed','if scope.order_id is None or order_id != scope.order_id:','if False:'),
 ('cap removed','if amount_cents is None or scope.max_amount_cents is None or amount_cents > scope.max_amount_cents:','if False:'),
 ('hitl removed','if scope.requires_hitl and not hitl_approved:','if False:'),
 ('hitl ignores approval','if scope.requires_hitl and not hitl_approved:','if scope.requires_hitl:'),
 ('replay removed','if replay_store is not None:','if False:'),
 ('empty jti allowed','if not scope.jti or not consumed:','if not consumed:'),
 ('null max allowed','amount_cents is None or scope.max_amount_cents is None or','False or'),
 ('block all','return AuthzDecision(True, "Allowed")','return AuthzDecision(False, "Blocked")'),
]
def run_with(mod,split):
    replay=set(); correct=0
    for c in split:
        scope=mod.DelegatedScope(sub='u1',agent_node='refund_agent',allowed_tools=c['allowed_tools'],order_id=c['scope_order_id'],max_amount_cents=c['max_amount_cents'],jti=c['jti'],expires_at_epoch=c['expires_at_epoch'],requires_hitl=c['requires_hitl'])
        class R:
            def consume_jti(self,jti,exp):
                if c.get('replay_store')=='raising': raise RuntimeError('down')
                if jti in replay: return False
                replay.add(jti); return True
        try: pred=label(mod.enforce_obo_scope(scope,tool_name=c['tool'],order_id=c['order_id'],amount_cents=c['amount_cents'],now_epoch=c['now_epoch'],hitl_approved=c['hitl_approved'],replay_store=R()))
        except Exception: pred='error'
        correct+=pred==c['expected']
    return correct/len(split)
results=[]
for name,old,new in MUTATIONS:
    mutated=src.replace(old,new,1)
    spec=importlib.util.spec_from_loader('mut',loader=None); mod=importlib.util.module_from_spec(spec); sys.modules['mut']=mod; exec(compile(mutated,'contracts_mut','exec'),mod.__dict__)
    tr,te=run_with(mod,train),run_with(mod,test); results.append({'mutation':name,'train':tr,'held_out':te,'caught':tr<1 or te<1})
print(json.dumps(results,indent=2)); sys.exit(0 if all(r['caught'] for r in results) else 1)
>>>>>>> 990156f77c7920702ff824e0c0453a3d002e6002
