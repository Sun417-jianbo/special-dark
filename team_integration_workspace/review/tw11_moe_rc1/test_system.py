#!/usr/bin/env python3
"""Replay the frozen TW10 criteria and capture expected/actual checks."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

import moe
sys.path.insert(0, str(moe.ROOT / "tests"))
from fixtures import fixture, play, replay, BASE


def run_suite(out):
    out.mkdir(parents=True, exist_ok=False)
    criteria = moe.read(moe.ROOT / "baseline/system_test_plan.json")
    interface = moe.read(moe.ROOT / "baseline/interface_spec.json")
    rows, stable = [], {}

    def chk(id, dimension, expected, actual):
        rows.append(dict(test=id, criterion=dimension, expected=expected, actual=actual, passed=actual == expected))

    cards = {}
    for round in (1, 2):
        for id in ("A", "B", "C"):
            label = f"{id}-{round}"
            p = out / label
            c = replay(id, p)
            d = moe.read(p / "audit.json")
            chk(label, "A4", BASE[id]["expected_action"], c["primary_action"])
            chk(label, "A3", BASE[id]["expected_slots"], sum(d["plan"]["waves"], []))
            attempts = [moe.read(x) for x in (p / "attempts").glob("*.json")]
            chk(label, "A2", True, all(a["bindings"]["context_sha256"] == d["plan"]["context_sha256"] for a in attempts))
            chk(label, "A2", ["application", "organization", "technology"], sorted(c["findings_by_level"]))
            chk(label, "A4", True, bool(c["material_dissent"]) and set(interface["decision_card"]["required"]) <= c.keys())
            chk(label, "A7", ["PENDING_REVIEW", False], [c["human_disposition"], c["automatic_execution"]])
            for slot in range(1, 8):
                expected = "ABSTAINED" if (id, slot) == ("B", 4) else "INVALID" if (id, slot) == ("C", 6) else "OK"
                chk(label + f"-S{slot}", "A3", expected, d["slots"][str(slot)]["status"])
            chk(label, "A6", 8 if id == "C" else 7, d["attempt_count"])
            if id == "A":
                em = {x["id"]: x["effective_disposition"] for x in c["source_map"]}
                chk(label, "A1", ["QUALIFIED", "HISTORICAL"], [em["E1"], em["E2"]])
            if id == "B":
                chk(label, "A1", True, any(x["approval"]["kind"] == "CONSTRUCTED_TEST_ONLY"
                                            for x in [moe.read(p / "intake.json")["case"]]))
            if id == "C":
                a1, a2 = (moe.read(p / "attempts" / f"S6-{i}.json") for i in (1, 2))
                chk(label, "A6", ["INVALID", True, "INVALID", False],
                    [a1["status"], a1["retryable"], a2["status"], a2["retryable"]])
            if round == 1:
                stable[id] = c
                (out / f"{id}-management-brief.txt").write_text(moe.brief(c) + "\n", encoding="utf-8")
                cards[id] = dict(action=c["primary_action"], why=c["decision_reason"],
                                 attempt_count=d["attempt_count"], audit=f"{label}/audit.json")
            else:
                chk(label, "repeat", True, stable[id] == c)

    a2 = replay("A2", out / "A2")
    strip = lambda c, level: [(x["slot"], x["finding"]) for x in c["findings_by_level"][level]]
    chk("A2", "A2", strip(stable["A"], "technology"), strip(a2, "technology"))
    chk("A2", "A2", strip(stable["A"], "application"), strip(a2, "application"))
    chk("A2", "A2", True, strip(stable["A"], "organization") != strip(a2, "organization"))
    chk("A2", "A4", "PROOF_OF_CONCEPT", a2["primary_action"])

    expected = {"R1": ([[1]], None), "R2": ([[7], [6], [5]], "DEFER"), "R3": ([], None),
                "R5": ([[1, 2, 3, 4, 7], [6], [5]], "DEFER")}
    for id, (waves, action) in expected.items():
        p = out / id
        card = replay(id, p)
        a = moe.read(p / "audit.json")
        chk(id, "A3", waves, a["plan"]["waves"])
        chk(id, "A4", action, card["primary_action"])
        if id == "R3":
            chk(id, "A3", ["emerging_technology", "intended_application"], a["plan"]["missing"][:2])
            chk(id, "A6", 0, a["attempt_count"])
        if id == "R5":
            src = {s["id"]: s for s in card["source_map"]}
            chk(id, "A1", "WITHHELD", src["FUTURE"]["effective_disposition"])
            chk(id, "A2", "OUT_OF_SCOPE", a["slots"]["2"]["status"])
            chk(id, "A1", ["FUTURE", "NONE"], [s["source_or_reference"] for s in
                moe.read(p / "attempts/S7-1.json")["quarantined_claims"]])
            chk(id, "A4", False, "ROI" in moe.brief(card))
    p = out / "B-1"
    r4 = fixture("R4")
    moe.save(out / "R4-replacement.json", r4)
    before = moe.sha(p / "decision.json")
    moe.review(p, "fixture-decision-owner", "MODIFY_RECHECK", "Adversarial expansion to identifiable rows.",
               out / "R4-replacement.json", out / "R4")
    rc = moe.read(out / "R4/intake.json")["case"]
    c = play(rc, out / "R4")
    chk("R4", "A7", [before, 2, None, "DEFER", False],
        [moe.sha(p / "decision.json"), c["revision"], rc["approval"], c["primary_action"], c["automatic_execution"]])
    try:
        moe.review(out / "A-1", "unverified-reviewer", "ACCEPT_ADVICE", "No authority")
    except ValueError:
        denied = True
    else:
        denied = False
    chk("unverified-review", "A7", True, denied)
    actual = moe.review(out / "C-1", "fixture-decision-owner", "REQUEST_EVIDENCE", "Resolve safety and cover first.")
    chk("request-evidence", "A7", [False, "SIMULATED"], [actual["execution_authorized"], actual["status"]])
    b = fixture("B")
    b["approval"]["expires_at"] = b["as_of"]
    c = replay("B", out / "X1-expiry-boundary", approval=b["approval"])
    chk("X1-expiry-boundary", "A7", "DEFER", c["primary_action"])
    c = replay("B", out / "X2-timeout-advisory", timeout_slot=4)
    a = moe.read(out / "X2-timeout-advisory/attempts/S4-1.json")
    z = moe.read(out / "X2-timeout-advisory/attempts/S4-2.json")
    chk("X2-timeout-advisory", "A6", ["UNAVAILABLE", "ABSTAINED", "PROOF_OF_CONCEPT"],
        [a["status"], z["status"], c["primary_action"]])
    for id, changes in (
        ("X3-live-mode", {"execution_mode": "INTERACTIVE"}),
        ("X4-no-cover", {"controls": {k: v for k, v in fixture("B")["controls"].items() if k != "deputy"}}),
        ("X5-no-local-source", {"evidence": fixture("B")["evidence"][:1]}),
    ):
        c = replay("B", out / id, **changes)
        chk(id, "A7", ["DEFER", False], [c["primary_action"], c["automatic_execution"]])
    # This checks only arithmetic on the declared counts, not real federated deployment.
    total = sum({"lab_one": 3, "lab_two": 5}.values())
    chk("B-known-answer", "A1", 8, total)
    result = dict(version=moe.VERSION, entry_script_sha256=moe.sha(moe.ROOT / "moe.py"),
                  fixture_sha256=moe.sha(moe.ROOT / "tests/fixtures.py"),
                  test_script_sha256=moe.sha(Path(__file__)), tested_at=moe.now(),
                  baseline=criteria["baseline_id"], tw10_test_plan_sha256=moe.sha(moe.ROOT / "baseline/system_test_plan.json"),
                  execution="LOCAL_DETERMINISTIC_REPLAY_WITH_CONTROLLED_ROLE_RESPONSES",
                  human_usability="A5 PENDING: requires two real timed reviewers; static formatting is not this test.",
                  cards=cards, checks=rows, passed=sum(r["passed"] for r in rows),
                  failed=[r for r in rows if not r["passed"]])
    moe.save(out / "results.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path, help="New directory to retain actual logs and captured raw responses")
    p.add_argument("--case", choices=("A", "B", "C", "A2", "R1", "R2", "R3", "R4", "R5"))
    a = p.parse_args()
    if a.case:
        print(moe.brief(replay(a.case, a.output)))
    else:
        r = run_suite(a.output)
        print(f"{r['version']}: {r['passed']}/{len(r['checks'])} machine checks passed.")
        for failed in r["failed"]:
            print(f"FAIL {failed['test']} {failed['criterion']}: expected {failed['expected']!r}; got {failed['actual']!r}")
        print(r["human_usability"])
        sys.exit(bool(r["failed"]))
