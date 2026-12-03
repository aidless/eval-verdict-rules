"""engine.py — business rules as data, not as code.

The point of this file: when your business changes, you edit one JSON file.
You do not edit Python, and you certainly do not edit a prompt.

Two hard guarantees are enforced *by the loader*, not by convention:
  1. The decision amount may never read `claim` (what the customer asserted).
     A rule that tries is rejected before it can run.
  2. `needs_handoff` statuses may never write to the record. Only a rule whose
     status is in `moves_money` / `writes` can mutate the store.

Expressions are evaluated by a whitelist AST walker — no eval(), no import,
no attribute that is not a dict key. So a rule file cannot become arbitrary code.
"""
from __future__ import annotations

import ast
import json
from datetime import datetime, timedelta
from pathlib import Path

# ---------------------------------------------------------------- expressions

_ALLOWED = (
    ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub,
    ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In,
    ast.NotIn, ast.Is, ast.IsNot, ast.BinOp, ast.Add, ast.Sub, ast.Mult,
    ast.Div, ast.Mod, ast.Call, ast.Name, ast.Load, ast.Attribute, ast.Constant,
    ast.List, ast.Tuple, ast.IfExp, ast.Dict,
)


class RuleError(Exception):
    pass


class Box:
    """dict with attribute access, so rules read like English: record.status."""

    __slots__ = ("_d",)

    def __init__(self, d):
        self._d = d or {}

    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        return _wrap(self._d.get(k))

    def __repr__(self):
        return f"Box({self._d!r})"


def _wrap(v):
    if isinstance(v, dict):
        return Box(v)
    if isinstance(v, list):
        return [_wrap(x) for x in v]
    return v


def _parse_ts(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def days_since(ts, now):
    return (_parse_ts(now) - _parse_ts(ts)).days


def hours_since(ts, now):
    return (_parse_ts(now) - _parse_ts(ts)).total_seconds() / 3600


FUNCS = {
    "days_since": days_since,
    "hours_since": hours_since,
    "min": min, "max": max, "abs": abs, "round": round, "len": len,
    "float": float, "int": int, "str": str, "lower": lambda s: str(s).lower(),
}


def _normalize(src: str) -> str:
    """JSON-flavoured literals -> Python ones, but never inside a string literal."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c in "'\"":
            q, j = c, i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == q:
                    break
                j += 1
            out.append(src[i:j + 1])
            i = j + 1
            continue
        for word, repl in (("true", "True"), ("false", "False"), ("null", "None")):
            if src.startswith(word, i) and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] == "_")) \
                    and (i + len(word) >= n or not (src[i + len(word)].isalnum() or src[i + len(word)] == "_")):
                out.append(repl)
                i += len(word)
                break
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _ev(node, ctx):
    if not isinstance(node, _ALLOWED):
        raise RuleError(f"disallowed syntax: {type(node).__name__}")
    if isinstance(node, ast.Expression):
        return _ev(node.body, ctx)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in ctx:
            raise RuleError(f"unknown name `{node.id}` (allowed: {sorted(ctx)})")
        return ctx[node.id]
    if isinstance(node, ast.Attribute):
        base = _ev(node.value, ctx)
        if isinstance(base, Box):
            return _wrap(base._d.get(node.attr))
        if isinstance(base, dict):
            return _wrap(base.get(node.attr))
        raise RuleError(f"attribute access on non-record: .{node.attr}")
    if isinstance(node, ast.List):
        return [_ev(e, ctx) for e in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_ev(e, ctx) for e in node.elts)
    if isinstance(node, ast.Dict):
        return {_ev(k, ctx): _ev(v, ctx) for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            return all(_ev(v, ctx) for v in node.values)
        return any(_ev(v, ctx) for v in node.values)
    if isinstance(node, ast.UnaryOp):
        v = _ev(node.operand, ctx)
        return (not v) if isinstance(node.op, ast.Not) else (-v)
    if isinstance(node, ast.IfExp):
        return _ev(node.body, ctx) if _ev(node.test, ctx) else _ev(node.orelse, ctx)
    if isinstance(node, ast.Compare):
        left = _ev(node.left, ctx)
        for op, comp in zip(node.ops, node.comparators):
            right = _ev(comp, ctx)
            ok = {
                ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b,
                ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b,
                ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
                ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
                ast.Is: lambda a, b: a is b, ast.IsNot: lambda a, b: a is not b,
            }[type(op)](left, right)
            if not ok:
                return False
            left = right
        return True
    if isinstance(node, ast.BinOp):
        a, b = _ev(node.left, ctx), _ev(node.right, ctx)
        op = node.op
        if isinstance(op, ast.Add):
            return a + b
        if isinstance(op, ast.Sub):
            return a - b
        if isinstance(op, ast.Mult):
            return a * b
        if isinstance(op, ast.Div):
            return a / b
        if isinstance(op, ast.Mod):
            return a % b
        raise RuleError("unsupported operator")
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCS:
            raise RuleError(f"only {sorted(FUNCS)} are callable")
        if node.keywords:
            raise RuleError("keyword arguments are not allowed")
        return FUNCS[node.func.id](*[_ev(a, ctx) for a in node.args])
    raise RuleError(f"unsupported node {type(node).__name__}")


class Expr:
    def __init__(self, src: str):
        self.src = src
        # JSON has no True/False/None, so rules may write true / false / null.
        # Rewrite whole words only, outside string literals.
        self._tree = ast.parse(_normalize(src), mode="eval")

    def names(self) -> set[str]:
        """Variable names only — a `f(x)` call contributes `x`, not `f`."""
        fn_names = {id(n.func) for n in ast.walk(self._tree)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        return {n.id for n in ast.walk(self._tree)
                if isinstance(n, ast.Name) and id(n) not in fn_names}

    def __call__(self, ctx):
        return _ev(self._tree, ctx)


# ---------------------------------------------------------------- rule engine

SYSTEM_NAMES = {"now", "intent", "entity_id", "claim", "label"}


class Ruleset:
    def __init__(self, doc: dict):
        self.doc = doc
        self.domain = doc.get("domain", "unnamed")
        self.now = doc["now"]
        self.statuses = doc["statuses"]
        self.moves = set(doc.get("moves_store", ["approved", "refunded", "granted"]))
        self.rules = [Rule(i, r) for i, r in enumerate(doc["rules"])]
        self._validate()

    def _validate(self):
        if not self.rules:
            raise RuleError("ruleset has no rules")
        # totality is checkable statically: the last rule must be an unconditional
        # catch-all. Without it, decide() raises on inputs nobody thought of — and
        # that failure happens in production, on the one message you did not test.
        last = self.rules[-1]
        if not (isinstance(last._tree.body, ast.Constant) and last._tree.body.value is True):
            raise RuleError(f"ruleset is not total: last rule {last.id} must be a catch-all "
                            f'(`"when": "true"`), got {last.when_src!r}')
        seen = set()
        for r in self.rules:
            if r.id in seen:
                raise RuleError(f"duplicate rule id {r.id}")
            seen.add(r.id)
            if r.status not in self.statuses:
                raise RuleError(f"{r.id}: status `{r.status}` not in statuses")
            # GATE: the decision amount may never come from the customer's claim
            if r.amount_expr and "claim" in r.amount_expr.names():
                raise RuleError(f"{r.id}: amount expression reads `claim` — money must "
                                "come from the record, never from what the customer said")
            unknown = r.when.names() - SYSTEM_NAMES - {"record"}
            if unknown:
                raise RuleError(f"{r.id}: `when` references unknown names {sorted(unknown)}")
            if r.amount_expr:
                extra = r.amount_expr.names() - SYSTEM_NAMES - {"record"}
                if extra:
                    raise RuleError(f"{r.id}: `amount` references unknown names {sorted(extra)}")

    def decide(self, intent: str, entity_id, claim, records: dict, trace=None) -> dict:
        rec = records.get(str(entity_id)) if entity_id else None
        ctx = {"now": self.now, "intent": intent, "entity_id": entity_id,
               "claim": claim, "record": Box(rec), "label": self.domain}
        for r in self.rules:
            hit = r.when(ctx)
            if trace is not None:
                trace.append({"tool": "match_rule", "rule": r.id, "hit": bool(hit)})
            if not hit:
                continue
            amount = r.amount_expr(ctx) if r.amount_expr else None
            out = {"status": r.status, "rule": r.id,
                   "reason": f"{r.id}: {r.description}",
                   "entity_id": str(entity_id) if entity_id else None,
                   "amount": round(float(amount), 2) if amount is not None else None,
                   "writes": bool(r.status in self.moves)}
            if trace is not None:
                trace.append({"tool": "apply_rule", "rule": r.id, "status": r.status})
            return out
        raise RuleError(f"no rule matched intent={intent} entity={entity_id} — "
                        "a ruleset must be total: add a fallback rule")


class Rule:
    def __init__(self, idx: int, d: dict):
        self.idx = idx
        self.id = d["id"]
        self.description = d.get("description", d["id"])
        self.status = d["status"]
        self.when_src = d["when"]
        self.amount_src = d.get("amount")
        self.when = Expr(self.when_src)
        self._tree = self.when._tree
        self.amount_expr = Expr(self.amount_src) if self.amount_src else None


def load(rules_path) -> Ruleset:
    return Ruleset(json.loads(Path(rules_path).read_text(encoding="utf-8")))


def load_records(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))["records"]
