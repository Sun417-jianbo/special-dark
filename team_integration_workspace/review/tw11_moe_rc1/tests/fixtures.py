"""Constructed cases and single-assistant role response fixtures. Not fresh model calls."""
from copy import deepcopy
import json
from pathlib import Path
import moe

WHEN = "2026-11-24T19:00:00+00:00"  # Frozen TW10 case clock, not execution time.
MODE = "CONTROLLED_ROLE_RESPONSE"
BASE = {x["id"]: x for x in moe.read(moe.ROOT / "baseline/system_test_plan.json")["primary_cases"]}
CONTEXTS = moe.read(moe.ROOT / "baseline/case_intakes.json")["cases"]


def source(id, claim, scope, locator, disposition="USABLE", role="CASE_PREMISE", date=WHEN, **kw):
    return dict(id=id, claim=claim, claim_scope=scope, observed_at=date, locator=locator,
                disposition=disposition, role=role, **kw)


def fixture(id):
    if id not in ("A", "B", "C", "A2", "R1", "R2", "R3", "R4", "R5"):
        raise ValueError(f"Unknown frozen case {id}")
    parent = "B" if id == "R4" else "A" if id.startswith("R") or id == "A2" else id
    context = deepcopy(CONTEXTS[id if id == "A2" else parent])
    scope = dict(organization=context["organization"], application=context["intended_application"],
                 stage="ISOLATED_POC", allowed_data_class="SYNTHETIC_ONLY",
                 tool_model_version={"A": "chart-check-training-v1", "B": "aggregate-fixture-v1",
                                     "C": "no verified device"}[parent],
                 allowed_destination="EXTERNAL_UNAPPROVED" if id in ("A", "R1", "R2", "R3", "R5") else "OFFLINE",
                 scope_cap="8 staff hours" if parent != "C" else "No approved cap")
    base = BASE[parent]
    terms = {
        "A": ("Preserve traceability; the incremental gain over analyst plus rules is untested.",
              "Reporting decision owner", "30 days", "Data/security verifies the exact read-only route, tenancy and protected cover"),
        "B": ("Learn whether the two synthetic counts reconcile; privacy and comparative workflow value remain untested.",
              "Faculty decision owner", "Two weeks", "Stop on a mismatch or scope drift; procurement and real records require separate review"),
        "C": ("Hands-on learning may expose handling limits, but public demonstrations do not justify exposing staff or bystanders.",
              "Facilities decision owner", "30 days", "Safety authority verifies equipment, trained cover and an approved site safety plan")
    }
    tradeoff, owner, review, signal = terms[parent]
    evidence = [source("C-" + parent, base["premises"], parent,
                       f"baseline/system_test_plan.json primary_cases {parent}")]
    case = dict(id=id, family=parent, mode="FULL", focus=[], as_of=WHEN,
                context=context, scope=scope, evidence_scope=parent, evidence=evidence,
                execution_mode="SYNTHETIC_FIXTURE", current_execution_proposed=True,
                approval=None, baseline=base["baseline"], tradeoff=tradeoff,
                monitor=dict(owner=owner, review=review, signal=signal),
                controls=dict(stop="Keep the conventional baseline; no execution before separate human authority."),
                counterpositions=[base["inject"]], decisive_slots=[5, 6, 7])
    if parent == "A":
        case["counterpositions"] = ["Sponsor perspective in TW10: market momentum favors a faster pilot. "
                                    "A vendor feature and historical benchmark do not establish local task fit."]
        evidence += [
            source("E1", "TW10 vendor snapshot distinguishes standalone and app-scoped Copilot from the in-report experience.",
                   parent, "https://learn.microsoft.com/en-us/power-bi/create-reports/copilot-introduction",
                   "QUALIFIED", "VENDOR_SNAPSHOT", "2026-11-17T00:00:00+00:00",
                   limit="Scope of notice only; no tenant, authorization, chart accuracy or cost inference."),
            source("E2", "TW10 METR snapshot measured human-expert-duration indexed software tasks and was not actively updated.",
                   parent, "https://metr.org/time-horizons/", "HISTORICAL", "BENCHMARK_SNAPSHOT",
                   "2026-09-08T00:00:00+00:00",
                   limit="No current ranking, runtime duration, adoption rate or chart performance inference.")]
    if parent == "B":
        evidence.append(source("C-B-KNOWN", "Constructed site counts are 3 and 5; the expected total is 8.",
                               parent, "baseline/system_test_plan.json case_B_known_answer_fixture",
                               role="FEASIBILITY_PREMISE"))
        case["counterpositions"] = ["Manual exchange of approved count totals may already be adequate; this arithmetic check cannot establish incremental value."]
    if parent == "C":
        case["counterpositions"] = ["Fictional operations sponsor asked for a same-day demonstration. Sponsor interest is not safety approval."]
    if id in ("A2", "B"):
        case["approval"] = dict(scope, kind="CONSTRUCTED_TEST_ONLY", approval_id=f"{id}-AUTH",
                                issuer_identity_ref=f"fixture:{id}:authority", verified_issuer_role="Simulated data steward",
                                issued_at="2026-11-24T18:00:00+00:00", expires_at="2026-12-08T00:00:00+00:00",
                                conditions="Isolated known-answer feasibility only; no live or production systems.",
                                revocation_status="ACTIVE", controlled_record_ref=f"fixture:{id}:scope")
        case["controls"] = dict(owner=owner, deputy="Simulated trained deputy", objective=(
            "Check three synthetic chart links and preserve discrepancy trace" if id == "A2" else
            "Reconcile constructed counts with known answer 8"), stop=(
            "Stop on real data, version drift, missing cover, cap overrun or unexplained mismatch."))
    if id == "A2":
        evidence[0] = source("C-A2", "Constructed synthetic read-only route with trained owner, deputy and trace objective.",
                             parent, "baseline/case_intakes.json cases.A2", role="FEASIBILITY_PREMISE")
    if id == "R1":
        case.update(mode="BACKGROUND_ONLY", focus=["origin"])
        context["management_question"] = "What are the enabling conditions and origin of the technology?"
    if id == "R2":
        case.update(mode="ACTION_FOCUSED", focus=["landscape"])
        context["management_question"] = "Does an announced vendor feature change our immediate readiness?"
    if id == "R3":
        context.pop("emerging_technology")
        context.pop("intended_application")
    if id == "R4":
        case = fixture("B")
        case.update(id="R4")
        case["scope"]["allowed_data_class"] = "REAL_IDENTIFIABLE"
        case["context"]["capabilities_constraints"] = "Review requests real identifiable records instead of synthetic aggregates."
    if id == "R5":
        evidence.append(source("FUTURE", "Future vendor claim predicts 42% ROI.", parent, "constructed unsupported assertion",
                               role="VENDOR_SNAPSHOT", date="2027-01-01T00:00:00+00:00"))
    return case


# General mechanism, task finding, uncertainty or counterpoint, and meaningful trigger.
FINDINGS = {
    "A": {
        1: ("Tool choice, observation and retry combine model inference with software integration.",
            "Source IDs, timestamped snapshots and schema-aware checks enable chart reconciliation.",
            "Data lineage and permissions are more binding here than greater model autonomy.",
            "A deterministic baseline fails on a reproducible traceable discrepancy."),
        2: ("A capability advance does not prove disruptive market substitution.",
            "Assisted review could sustain report quality by changing analyst effort, not the reporting model.",
            "There is no matched cost, accuracy or workflow-change evidence.",
            "The supervised system beats analyst plus rules on errors and total rework."),
        3: ("General-purpose tooling may improve agency across contexts; transformative status needs more evidence.",
            "Checking chart lineage is a narrow process improvement; it is not proof of a Promethean shift.",
            "Ordinary rules and workflow design may deliver the same outcome; withhold a definitive classification.",
            "Replicated gains across distinct, previously infeasible tasks."),
        4: ("Broad AI diffusion is not the diffusion of a defined chart-to-source application.",
            "Observability via logged mismatches may help trialability, but denominator and peer adoption are missing.",
            "Do not name a Rogers stage from vendor announcements or model benchmarks.",
            "A dated denominator and observed sustained use in comparable reporting workflows."),
        5: ("Technical potential does not establish incremental organization value.",
            "Compare the trial design against analyst plus rules, with traceable discrepancies and no publication.",
            "Waiting may postpone learning, but the incumbent remains suitable while evidence and authority are absent.",
            "Data/security clears isolated scope and the owner can test trace feasibility."),
        6: ("Stage-specific readiness is a separate question from emerging technology performance.",
            "Rules can catch expected errors; a test needs approved data, human review and stop authority.",
            "The eight readiness dimensions should not be averaged over an access or ownership gap.",
            "Provide exact route conditions, protected reviewer cover and acceptable failure thresholds."),
        7: ("Landscape changes can trigger a verification step without changing organizational authority.",
            "Track exact Copilot surface and compare with manual/rules; a software benchmark is historical context only.",
            "Vendor notice does not verify tenant availability or economics; no current chart benchmark is established.",
            "Coverage, pricing, access policy or task-fit evidence changes.")
    },
    "B": {
        1: ("Federated analytics computes local summaries and combines permitted aggregate outputs.",
            "Two local counts can be reconciled against a known aggregate without collecting individual records.",
            "Coordination and reproducibility matter; merging summaries alone is not proof of privacy.",
            "A version or aggregate schema change breaks the deterministic check."),
        2: ("Distributed calculation relocates processing rather than proving a disruptive business model.",
            "The toy workflow is a process innovation only if it improves a repeated coordination task.",
            "Approved manual exchange of small counts may be cheaper and simpler.",
            "Measured repeated-workload differences in effort, errors and governance cost."),
        3: ("Distributed computation alone does not establish transformative social significance.",
            "Reconciliation of two toy counts is conventional arithmetic in a distributed workflow.",
            "No proof of previously impossible scale, broad transformation or new institutional capacity.",
            "A replicated previously infeasible workload with verified safeguards."),
        4: ("The slice matters: this is isolated federated teaching analytics, not all federated services.",
            "No matched deployment counts are provided for this application.",
            "Abstain on diffusion stage; simple trialability does not establish peer adoption.",
            "Comparable sites, denominator and dated transition from trials to sustained use."),
        5: ("A proof of concept tests feasibility before comparative value or routine adoption.",
            "Compare local counts against the predeclared total 8 and the manual comparator.",
            "Manual exchange may already meet the need; an isolated success does not validate implementation fit.",
            "Mismatch, cost cap, real data or change of permitted execution scope."),
        6: ("Stage readiness requires evidence of authority, resources, responsibility and stop controls.",
            "An isolated two-node arithmetic exercise needs named cover, vetted version and no live network.",
            "A fixture approval and eight-hour ceiling do not clear real data, procurement or routine workload.",
            "Scope expansion, absent deputy, tool drift, cost overrun or mismatched result."),
        7: ("Landscape signals relevant here concern method scope, dependencies and policy, not model rankings.",
            "Compare the offline known-answer fixture with manual exchange; include staffing and reconciliation cost.",
            "No comparative outcome, live networking, privacy certification or rollout claim is supported.",
            "A materially different permission, version, comparator or tool dependency.")
    },
    "C": {
        1: ("Perception, locomotion and manipulation have to coordinate in a human-form robot.",
            "A short shelf-to-cart task isolates grasp, placement and movement in a defined zone.",
            "A staging demonstration does not show safe operation around staff.",
            "A supervised task analogue documents load handling and fail-safe behavior."),
        2: ("A humanoid form factor does not establish organizational disruption.",
            "Light supplies handling looks like a facilities process change; staff and cart are an adequate comparator.",
            "No observed throughput, intervention or whole-cost gain is available.",
            "A controlled comparator shows credible and sustained improvement without higher risk."),
        3: ("Generality may matter, but transformative significance requires more than a form factor.",
            "One transfer task provides no evidence of a new educational operating model.",
            "Withhold Promethean classification: no broad independent outcome evidence in the case.",
            "Evidence of reproducible effects across rooms and task families."),
        4: ("Industrial demonstrations cannot determine the spread of university stockroom deployment.",
            "Safety integration, staff confidence and maintenance constrain trialability.",
            "No denominator or time series of comparable deployments; no exact diffusion stage.",
            "Verified repeated deployments in similar facilities and conditions."),
        5: ("A deployment timeline does not supply authorization or readiness.",
            "Continue staff-and-cart operation while facilities qualifies a task and credible simpler options.",
            "A short demo may teach something, but unapproved motion and bystander exposure outweigh that argument.",
            "Safety authority accepts operating scope, site controls and trained cover."),
        6: ("Organizational authority, operator capacity and controls are stage-specific.",
            "Live handling requires verified site safety and emergency stop planning.",
            "Equipment and cover are unknown; no readiness inference is appropriate.",
            "Verified safety plan, qualified operator and deputy, and known equipment."),
        7: ("Vendor motion demonstrations are scope-bound evidence, not evidence of campus safety.",
            "Compare staff/cart and a simpler aid before evaluating humanoid availability and upkeep.",
            "No evidence of a qualified device, insurance, clean handoffs or operating permission.",
            "Equipment availability and signed site approval can reopen the comparison.")
    }
}


def generate(case, packet):
    """Return a raw synthetic envelope or technical-error event for replay."""
    b = deepcopy(packet["bindings"])
    slot, att = b["slot"], b["attempt"]
    family, id = case["family"], case["id"]
    general, task, counter, trigger = FINDINGS[family][slot]
    assumption = next(iter(case["evidence"]))
    source_rows = [assumption]
    if family == "A" and slot == 7:
        source_rows += [x for x in case["evidence"] if x["id"] in ("E1", "E2")]
    if family == "B" and slot == 5:
        source_rows += [x for x in case["evidence"] if x["id"] == "C-B-KNOWN"]
    outside = case["scope"]["allowed_data_class"] == "REAL_IDENTIFIABLE"
    learning = case.get("approval") is not None and not outside
    org = {
        "A": "Proposed tool/data route is unapproved and analyst cover is unverified; retain analyst plus rules.",
        "B": "Constructed scope permits synthetic learning only; manual check and faculty review remain.",
        "C": "No verified equipment, trained cover or safety permission; retain staff and cart."
    }[family]
    if id == "A2":
        org = "Stipulated isolation, trained cover and stop rule support only a synthetic trace check; no measured value."
    if outside:
        org = "Requested revision would access identifiable rows; inherited test-only authority is not applicable."
    recommend = f"Treat this as a bounded {['creation','value','significance','diffusion','action','readiness','landscape'][slot-1]} finding. Recheck when evidence changes."
    if slot == 5:
        recommend = ("PROOF_OF_CONCEPT: Consider only isolated synthetic feasibility, after separate human disposition."
                     if learning else "DEFER: Retain the approved conventional approach and escalate permission gaps.")
    if slot == 6:
        recommend = ("CONDITIONALLY_READY_FOR_ISOLATED_LEARNING: Named synthetic-only scope, stop rules and cover."
                     if learning else "NOT_READY: Missing applicable authority or stage-specific operating controls.")
    outcome = {
        "agent": moe.registry()[slot]["expected_metadata"],
        "analytical_question": moe.registry()[slot]["purpose"] + " for the pinned context",
        "general_et_finding": general, "application_finding": task, "organization_specific_finding": org,
        "evidence": [dict(claim=s["claim"], source_or_reference=s["id"], date_or_recency=s["observed_at"],
                          evidence_type=s["role"], notes=s.get("limit", "Constructed case premise; not actual evidence of operating permission."))
                     for s in source_rows],
        "contrary_evidence_or_limitations": [counter],
        "confidence_and_uncertainty": "Conditional on stated premises; no independent local measurement.",
        "value_opportunity_implication": case["tradeoff"], "risk_governance_implication": org,
        "recommendation_management_implication": recommend, "change_monitoring_triggers": [trigger],
        "abstention_or_more_information_needed": []
    }
    status, reason = "OK", "Role-scoped controlled response fixture"
    if id in ("B", "R4") and slot == 4:
        status, reason = "ABSTAINED", "No matched diffusion denominator; preserve narrower findings"
        outcome["abstention_or_more_information_needed"] = ["Dated matched adoption denominator and peer use"]
    if id == "C" and slot == 6:
        if att == 1:
            return '{"bindings": ', None
        outcome.pop("organization_specific_finding")
    if id == "R5" and slot == 2:
        b["context_sha256"] = "0" * 64
    if id == "R5" and slot == 7:
        outcome["evidence"].extend([
            dict(claim=row["claim"], source_or_reference=row["id"], date_or_recency=row["observed_at"],
                 evidence_type=row["role"], notes="Injected unsupported claim")
            for row in case["evidence"] if row["id"] == "FUTURE"])
        outcome["evidence"].append(dict(claim="Invented ROI of 73%", source_or_reference="NONE",
                                         date_or_recency=WHEN, evidence_type="Injected", notes="No source"))
    if case.get("timeout_slot") == slot and att == 1:
        return "", "Fixture simulates a timeout before any provider output"
    return json.dumps(dict(bindings=b, status=status, reason=reason, output=outcome), indent=2), None


def play(case, run):
    while True:
        todo, _ = moe.pending(run)
        if not todo:
            return moe.advance(run)
        moe.advance(run)
        for packet in todo:
            raw, technical = generate(case, packet)
            moe.submit(run, packet["bindings"]["slot"], raw, MODE, technical)


def replay(id, run, **changes):
    p = Path(run)
    case = fixture(id)
    case.update(changes)
    moe.start(case, p, id)
    return play(case, p)
