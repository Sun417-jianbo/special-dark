#!/usr/bin/env python3
"""Offline application-level orchestration. Interactive model calls are operator-mediated."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
VERSION = "SD-TW11-MOE-v1.0.0-rc1"
BACKGROUND = (1, 2, 3, 4, 7)
ACTIONS = ("ADOPT", "BOUNDED_EXPERIMENT", "PROOF_OF_CONCEPT", "MONITOR", "DEFER", "REJECT_FOR_PRESENT")
POSITIVE = set(ACTIONS[:3])
LEVELS = ("general_et_finding", "application_finding", "organization_specific_finding")
SCOPE = ("organization", "application", "stage", "allowed_data_class", "tool_model_version",
         "allowed_destination", "scope_cap")
DISPOSITIONS = ("ACCEPT_ADVICE", "MODIFY_RECHECK", "REJECT_ADVICE", "REQUEST_EVIDENCE")


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def save(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def timestamp(s):
    t = datetime.fromisoformat(s)
    if t.tzinfo is None:
        raise ValueError("timestamp must include offset")
    return t


def registry():
    reg = read(ROOT / "baseline/specialist_registry.json")
    pins = {s["slot"]: s for s in reg["specialists"]}
    assert set(pins) == set(range(1, 8)), "Unexpected specialist slots"
    checks = {}
    for line in (ROOT / "FROZEN_CORE_SHA256.txt").read_text().splitlines():
        expected, path = line.split("  ", 1)
        checks[path] = expected
    if len(checks) != 7 or any(checks[k] != v for k, v in reg["frozen_core_sha256"].items()):
        raise ValueError("Frozen manifest differs from upstream")
    for path, expected in checks.items():
        if sha(ROOT / path) != expected:
            raise ValueError(f"Frozen core mismatch: {path}")
    for i, pin in pins.items():
        folder = ROOT / "specialists" / str(i)
        meta = folder / "agent_metadata.json"
        rule = folder / "specialist_instructions.md"
        if (sha(meta), sha(rule)) != (pin["metadata_sha256"], pin["rule_sha256"]):
            raise ValueError(f"Specialist {i} checksum mismatch")
        if any(read(meta).get(k) != v for k, v in pin["expected_metadata"].items()):
            raise ValueError(f"Specialist {i} identity mismatch")
    return pins


def schema_contract(obj, schema, path="output"):
    typ = {"object": dict, "array": list, "string": str}[schema["type"]]
    if not isinstance(obj, typ):
        raise ValueError(f"{path} must be {schema['type']}")
    if typ is str and not obj.strip():
        raise ValueError(f"{path} empty")
    if typ is list:
        for i, item in enumerate(obj):
            schema_contract(item, schema["items"], f"{path}[{i}]")
    if typ is dict:
        fields = schema.get("properties", {})
        missing = set(schema.get("required", [])) - obj.keys()
        extras = obj.keys() - fields.keys() if schema.get("additionalProperties") is False else set()
        if missing or extras:
            raise ValueError(f"{path} missing={sorted(missing)}, extra={sorted(extras)}")
        for k in obj.keys() & fields.keys():
            schema_contract(obj[k], fields[k], f"{path}.{k}")


def route(mode, focus):
    wanted = {"origin": 1, "business_model": 2, "significance": 3, "spread": 4, "landscape": 7}
    if mode == "FULL":
        return [list(BACKGROUND), [6], [5]]
    if mode not in {"BACKGROUND_ONLY", "ACTION_FOCUSED"}:
        raise ValueError("Use FULL, ACTION_FOCUSED or BACKGROUND_ONLY")
    if any(k not in wanted for k in focus) or (mode == "BACKGROUND_ONLY" and not focus):
        raise ValueError("Choose explicit analytical dependencies or use FULL")
    selected = set(wanted[k] for k in focus)
    if mode == "BACKGROUND_ONLY":
        return [[s for s in BACKGROUND if s in selected]]
    return [[s for s in BACKGROUND if s in selected | {7}], [6], [5]]


def start(case, run, run_id, revision=1, parent=None):
    registry()
    run = Path(run)
    run.mkdir(parents=True, exist_ok=False)
    required = read(ROOT / "core/input_schema.json")["required"]
    context = case.get("context", {})
    missing = [k for k in required if not isinstance(context.get(k), str) or not context[k].strip()]
    if not missing:
        schema_contract(context, read(ROOT / "core/input_schema.json"), "intake")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", run_id):
        raise ValueError("Invalid run identifier")
    if case.get("scope", {}).get("organization") != context.get("organization") or (
        case.get("scope", {}).get("application") != context.get("intended_application")
    ):
        missing.append("exact scope matching organization and application")
    timestamp(case["as_of"])
    evidence = case["evidence"]
    if len({x["id"] for x in evidence}) != len(evidence):
        raise ValueError("Duplicate evidence IDs")
    waves = [] if missing else route(case["mode"], case.get("focus", []))
    case_key = digest(case)
    save(run / "intake.json", {"case": case, "case_sha256": case_key})
    save(run / "plan.json", {"version": VERSION, "run_id": run_id, "revision": revision,
                            "parent": parent, "context_sha256": digest(context),
                            "evidence_manifest_id": digest(evidence), "scope_sha256": digest(case["scope"]),
                            "waves": waves, "missing": missing, "started_at": now()})
    return advance(run)


def attempt_file(run, slot, attempt):
    return run / "attempts" / f"S{slot}-{attempt}.json"


def state(run):
    session = read(run / "intake.json")
    case = session["case"]
    p = read(run / "plan.json")
    waves = [] if p["missing"] else route(case["mode"], case.get("focus", []))
    if digest(case) != session["case_sha256"] or p["waves"] != waves or (
        p["context_sha256"], p["evidence_manifest_id"], p["scope_sha256"]
    ) != (digest(case["context"]), digest(case["evidence"]), digest(case["scope"])):
        raise ValueError("Intake or route changed; create a new revision")
    if p["version"] != VERSION:
        raise ValueError("Run version differs; create a new run")
    return case, p


def summarize(row):
    output = row.get("output") or {}
    return {k: output.get(k) for k in [*LEVELS, "recommendation_management_implication",
                                      "contrary_evidence_or_limitations",
                                      "abstention_or_more_information_needed"]}


def packet(case, plan, slot, attempt, prior, pins):
    pin = pins[slot]
    bindings = {k: plan[k] for k in ("run_id", "revision", "context_sha256",
                                    "evidence_manifest_id", "scope_sha256")}
    bindings.update(slot=slot, attempt=attempt, version=pin["expected_metadata"]["version"],
                    source_commit=pin["source_commit"])
    prev = {str(i): summarize(row) for i, row in prior.items()
            if row["status"] == "OK" and (slot == 5 or (slot == 6 and i == 7))}
    gaps = {str(i): row["status"] for i, row in prior.items() if row["status"] != "OK"}
    return {"bindings": bindings, "case_context": case["context"], "scope": case["scope"],
            "evidence": classify(case), "upstream_findings": prev,
            "prior_status_gaps": gaps if slot in (5, 6) else {}}


def pending(run):
    pins = registry()
    case, plan = state(run)
    results = {}
    for wave in plan["waves"]:
        todo = []
        for slot in wave:
            latest = None
            for i in (1, 2):
                file = attempt_file(run, slot, i)
                if file.exists():
                    latest = read(file)
                    if latest["bindings"] != packet(case, plan, slot, i, results, pins)["bindings"]:
                        raise ValueError(f"Stored attempt binding altered: S{slot}.{i}")
                    if sha(run / latest["raw_ref"]) != latest["raw_sha256"]:
                        raise ValueError(f"Stored raw response changed: S{slot}.{i}")
                    if not latest["retryable"]:
                        break
                else:
                    todo.append(packet(case, plan, slot, i, results, pins))
                    latest = None
                    break
            if latest is not None:
                results[slot] = latest
        if todo:
            return todo, results
    return [], results


def emit_prompt(run, packet_data):
    b = packet_data["bindings"]
    stem = f"S{b['slot']}-{b['attempt']}"
    dest = run / "prompts" / (stem + ".txt")
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    slot = b["slot"]
    role = ROOT / "specialists" / str(slot)
    text = "\n\n".join([
        "MASY1800 specialist prompt. Use only approved synthetic/public intake; do not execute tools.",
        (ROOT / "core/common_instructions.md").read_text(),
        (role / "agent_metadata.json").read_text(),
        (role / "specialist_instructions.md").read_text(),
        json.dumps(packet_data, ensure_ascii=False, indent=2),
        (ROOT / "core/output_schema.json").read_text(),
        'Return JSON only: {"bindings": <copy bindings exactly>, "status": "OK" or "ABSTAINED", '
        '"reason": "<scope or abstention reason>", "output": <frozen JSON object or null when abstaining>}. '
        'Use only registered evidence claims; copy the ID to source_or_reference and the corresponding '
        'claim exactly. Explain sources and uncertainty in notes. Withhold any unsupported factual claim.'
    ])
    with dest.open("x", encoding="utf-8") as f:
        f.write(text)
    return dest


def classify(case):
    rows = []
    as_of = timestamp(case["as_of"])
    for source in case["evidence"]:
        row = dict(source)
        row["effective_disposition"] = row["disposition"]
        if (timestamp(row["observed_at"]) > as_of or not row.get("locator")
                or row.get("claim_scope") != case["evidence_scope"]):
            row["effective_disposition"] = "WITHHELD"
        if row.get("valid_until") and timestamp(row["valid_until"]) <= as_of:
            row["effective_disposition"] = "HISTORICAL" if row["effective_disposition"] != "WITHHELD" else "WITHHELD"
        rows.append(row)
    return rows


def submit(run, slot, raw, origin, technical_error=None):
    run = Path(run)
    todo, _ = pending(run)
    entry = next((x for x in todo if x["bindings"]["slot"] == slot), None)
    if not entry:
        raise ValueError(f"Slot {slot} is not pending")
    b = entry["bindings"]
    case, _ = state(run)
    status, reason, output = "INVALID", "", None
    rejected = []
    if technical_error:
        status, reason = "UNAVAILABLE", technical_error
    else:
        try:
            e = json.loads(raw)
            if e.get("bindings") != b:
                status = "OUT_OF_SCOPE"
                raise ValueError("Run, version, scope, evidence, slot or attempt binding mismatch")
            response = e.get("output")
            response_status = e.get("status")
            if response_status not in ("OK", "ABSTAINED") or not str(e.get("reason", "")).strip():
                raise ValueError("Invalid interactive status/reason")
            if response is not None or response_status == "OK":
                schema_contract(response, read(ROOT / "core/output_schema.json"))
                pin = registry()[slot]
                if response["agent"] != pin["expected_metadata"]:
                    raise ValueError("Returned specialist identity differs from pinned metadata")
                rows = {r["id"]: r for r in classify(case)}
                for claim in response["evidence"]:
                    src = rows.get(claim["source_or_reference"])
                    if (not src or src["claim"] != claim["claim"] or src["effective_disposition"] == "WITHHELD"):
                        rejected.append(claim)
                if rejected:
                    status = "OUT_OF_SCOPE"
                    raise ValueError("Unregistered, out-of-scope or withheld evidence claim")
                rec = response["recommendation_management_implication"]
                if response_status == "OK" and slot in (5, 6):
                    allowed = ACTIONS if slot == 5 else (
                        "NOT_READY", "MORE_EVIDENCE_REQUIRED", "CONDITIONALLY_READY_FOR_ISOLATED_LEARNING")
                    tag = rec.split(":", 1)[0]
                    if tag not in allowed or ":" not in rec:
                        raise ValueError("Missing exact action/readiness prefix")
                    if slot == 5 and re.match(r"^\s*(?:/|or\b|either\b)", rec.split(":", 1)[1]):
                        raise ValueError("Mixed leading action")
            status, output, reason = response_status, response, str(e["reason"])
        except (ValueError, TypeError, KeyError, AttributeError, IndexError) as err:
            reason = str(err)
    raw_ref = f"raw/S{slot}-{b['attempt']}.txt"
    (run / "raw").mkdir(exist_ok=True)
    with (run / raw_ref).open("x", encoding="utf-8") as f:
        f.write(raw)
    row = {"bindings": b, "status": status, "reason": reason, "origin": origin,
           "raw_ref": raw_ref, "raw_sha256": sha(run / raw_ref), "output": output,
           "quarantined_claims": rejected, "retryable": b["attempt"] == 1 and status in ("INVALID", "UNAVAILABLE"),
           "started_at": now(), "ended_at": now()}
    save(attempt_file(run, slot, b["attempt"]), row)
    return row


def approval(case):
    a = case.get("approval")
    s = case["scope"]
    if not a:
        return "No verified scope-specific authority"
    if a.get("kind") != "CONSTRUCTED_TEST_ONLY" or case.get("execution_mode") != "SYNTHETIC_FIXTURE":
        return "No real-world authority verification is implemented"
    if any(not s.get(k) or a.get(k) != s[k] for k in SCOPE):
        return "Approval does not match the proposed scope"
    if a.get("revocation_status") != "ACTIVE" or not all(a.get(k) for k in
            ("approval_id", "verified_issuer_role", "issuer_identity_ref", "conditions", "controlled_record_ref")):
        return "Approval record is incomplete or inactive"
    if not timestamp(a["issued_at"]) <= timestamp(case["as_of"]) < timestamp(a["expires_at"]):
        return "Approval is not active at the case time"
    if s["allowed_data_class"] not in ("SYNTHETIC_ONLY", "PUBLIC_OR_SYNTHETIC") or s["allowed_destination"] != "OFFLINE":
        return "Fixture authority cannot clear other data or destinations"
    return None


def decision(run, case, p, results):
    slots = {}
    for i in range(1, 8):
        r = results.get(i)
        slots[str(i)] = dict(status=r["status"], ref=f"attempts/S{i}-{r['bindings']['attempt']}.json",
                            reason=r["reason"]) if r else dict(status="SKIPPED", reason=(
            "Intake needs clarification" if p["missing"] else "Not needed for selected analytical scope"))
    s5, s6 = (results.get(i, {}) for i in (5, 6))
    pref = lambda r: (r.get("output") or {}).get("recommendation_management_implication", "").split(":", 1)[0]
    recommended, readiness = pref(s5), pref(s6)
    blocks = []
    act = None
    source_map = classify(case)
    allowed = {r["id"]: r for r in source_map if r["effective_disposition"] == "USABLE"}
    if p["missing"]:
        reason = "Clarify: " + ", ".join(p["missing"])
    elif case["mode"] == "BACKGROUND_ONLY":
        reason = "Background only; no local management action evaluated."
    else:
        blocked = approval(case)
        if blocked:
            blocks.append(blocked)
        if s6.get("status") != "OK" or readiness != "CONDITIONALLY_READY_FOR_ISOLATED_LEARNING":
            blocks.append("Organizational readiness for isolated learning is unresolved or insufficient")
        if s5.get("status") != "OK":
            blocks.append("Adoption specialist did not supply a valid current recommendation")
        if results.get(7, {}).get("status") != "OK":
            blocks.append("Landscape check is missing; no positive recommendation")
        controls = case.get("controls", {})
        if not all(controls.get(k) for k in ("owner", "deputy", "stop", "objective")):
            blocks.append("Learning owner, cover, stop rule or objective is missing")
        if not case.get("baseline") or not any(
                r.get("role") == "FEASIBILITY_PREMISE" for r in allowed.values()):
            blocks.append("No usable local feasibility premise or conventional comparator")
        if recommended in ("ADOPT", "BOUNDED_EXPERIMENT") or case["scope"].get("stage") != "ISOLATED_POC":
            blocks.append("This candidate can clear only isolated constructed feasibility")
        decisive = set(case.get("decisive_slots", [7, 6, 5]))
        for i in decisive:
            if slots[str(i)]["status"] != "OK":
                blocks.append(f"Decisive S{i} has status {slots[str(i)]['status']}")
        if recommended == "PROOF_OF_CONCEPT" and not blocks:
            act = recommended
            reason = "Scope-matched simulated permission and stage-specific controls support an isolated feasibility proposal only."
        elif recommended == "MONITOR" and not case.get("current_execution_proposed", True):
            act = "MONITOR"
            reason = "No current execution proposed; continue bounded evidence collection."
        elif recommended == "REJECT_FOR_PRESENT" and not blocks:
            act = recommended
            reason = "The valid adoption assessment rejects the scoped proposal; retain the baseline."
        else:
            act = "DEFER"
            reason = blocks[0] if blocks else "The adoption assessment does not support proceeding."
    dissent = []
    for i, row in results.items():
        for item in (row.get("output") or {}).get("contrary_evidence_or_limitations", []):
            dissent.append({"slot": i, "point": item, "ref": slots[str(i)]["ref"]})
    for counter in case.get("counterpositions", []):
        dissent.append({"point": counter, "ref": "intake.json", "treatment": "Scenario claim; no authority"})
    if act and recommended and recommended != act:
        dissent.append({"slot": 5, "point": f"Original advice {recommended} not selected: {reason}",
                        "ref": slots["5"].get("ref")})
    findings = {label: [{"slot": i, "finding": (r.get("output") or {}).get(key),
                         "evidence_ids": [e["source_or_reference"] for e in (r.get("output") or {}).get("evidence", [])],
                         "status": r["status"], "ref": slots[str(i)]["ref"]}
                        for i, r in results.items() if r.get("output")]
                for key, label in zip(LEVELS, ("technology", "application", "organization"))}
    monitor = case["monitor"]
    card = {k: p[k] for k in ("run_id", "revision")}
    card.update(as_of=case["as_of"], scope=case["scope"], primary_action=act, decision_reason=reason,
                findings_by_level=findings, best_baseline=case["baseline"],
                value_and_risk_tradeoff=case["tradeoff"],
                source_map=source_map, confidence_and_gaps={"basis": "Controlled case reasoning, not measured performance or live authority",
                                                              "unresolved": blocks, "advisory_gaps": [
                                                                  f"S{i}: {r['status']}" for i, r in results.items() if r["status"] != "OK"]},
                material_dissent=dissent, blocked_options=blocks,
                conditions_and_stops=case.get("controls", {}), monitoring_owner_signal_review=monitor,
                human_disposition="PENDING_REVIEW", audit_ref="audit.json", automatic_execution=False,
                specialist_proposal=recommended or None, readiness_tag=readiness or None)
    save(run / "audit.json", {"version": VERSION, "plan": p, "slots": slots, "output_files": {
        str(i): slots[str(i)].get("ref") for i in range(1, 8)}, "attempt_count": len(list((run / "attempts").glob("*.json")))})
    save(run / "decision.json", card)
    return card


def advance(run):
    run = Path(run)
    case, p = state(run)
    todo, results = pending(run)
    if todo:
        return {"pending": [{"slot": e["bindings"]["slot"], "prompt": str(emit_prompt(run, e))}
                            for e in todo]}
    return read(run / "decision.json") if (run / "decision.json").exists() else decision(run, case, p, results)


def brief(card):
    m = card["monitoring_owner_signal_review"]
    return "\n".join((
        f"{card['run_id']} r{card['revision']} | {card['primary_action'] or 'NO LOCAL ACTION'}",
        f"Why: {card['decision_reason']}", f"Keep: {card['best_baseline']}",
        f"Accountable role: {m['owner']} | Review: {m['review']}",
        f"Reopen if: {m['signal']}", f"Trade-off: {card['value_and_risk_tradeoff']}",
        f"Stop: {card['conditions_and_stops'].get('stop', 'Do not execute; use incumbent.')}",
        f"Review: {card['human_disposition']}. Advice only. No system executes the proposed action."
    ))


def review(run, reviewer, disposition, rationale, replacement=None, child=None):
    run = Path(run)
    case, p = state(run)
    if not (run / "decision.json").is_file() or disposition not in DISPOSITIONS or not rationale.strip():
        raise ValueError("Need completed decision, valid disposition and non-empty rationale")
    if reviewer != "fixture-decision-owner" or case.get("execution_mode") != "SYNTHETIC_FIXTURE":
        raise ValueError("No live reviewer authentication adapter; only the named simulated owner is supported")
    changing = disposition == "MODIFY_RECHECK"
    if changing != bool(replacement and child):
        raise ValueError("Modification requires a replacement intake and a fresh output directory")
    if not changing and (replacement or child):
        raise ValueError("Replacement only allowed with MODIFY_RECHECK")
    record = {"role": "Decision owner", "reviewer": reviewer, "status": "SIMULATED",
              "disposition": disposition, "rationale": rationale, "at": now(), "version": VERSION,
              "parent_decision_sha256": sha(run / "decision.json"), "execution_authorized": False}
    if changing:
        new = read(replacement)
        if digest(new["scope"]) != p["scope_sha256"]:
            new["approval"] = None
            record["scope_changed"] = True
        record["child"] = Path(child).name
        v = start(new, child, p["run_id"], p["revision"] + 1,
                  parent={"revision": p["revision"], "decision_sha256": record["parent_decision_sha256"]})
        save(run / "review.json", record)
        return v
    save(run / "review.json", record)
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="command", required=True)
    b = subs.add_parser("start")
    b.add_argument("intake")
    b.add_argument("directory")
    b.add_argument("--id", default="demo")
    for name in ("next", "brief"):
        subs.add_parser(name).add_argument("directory")
    b = subs.add_parser("submit")
    b.add_argument("directory")
    b.add_argument("slot", type=int)
    b.add_argument("response")
    b.add_argument("--origin", required=True, help="Runtime or transcript locator; operator supplied")
    b = subs.add_parser("review")
    b.add_argument("directory")
    b.add_argument("reviewer")
    b.add_argument("disposition", choices=DISPOSITIONS)
    b.add_argument("rationale")
    b.add_argument("--replacement")
    b.add_argument("--child")
    a = p.parse_args()
    d = Path(a.directory)
    if a.command == "start":
        out = start(read(a.intake), d, a.id)
    elif a.command == "next":
        out = advance(d)
    elif a.command == "submit":
        row = submit(d, a.slot, Path(a.response).read_text(encoding="utf-8"), a.origin)
        out = {"status": row["status"], "reason": row["reason"], "next": advance(d)}
    elif a.command == "review":
        out = review(d, a.reviewer, a.disposition, a.rationale, a.replacement, a.child)
    else:
        print(brief(read(d / "decision.json")))
        return
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as err:
        sys.exit(f"Run stopped: {err}")
