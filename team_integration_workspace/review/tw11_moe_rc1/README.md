# Special Dark TW11 Mixture of Experts

The team reviewed `SD-TW11-MOE-v1.0.0-rc1` and accepted it for a controlled
demonstration. This is not approval to deploy. The two-person A5 timed human review
is still pending. No timing or reviewer results are implied by the team decision.

## Run the frozen candidate

Run from this directory with Python 3 and no external packages or API key.
Each output path must be new.

```sh
python3 -B tools/check_frozen_core.py
python3 -B test_system.py ./demo-A --case A
python3 -B test_system.py ./demo-B --case B
python3 -B test_system.py ./demo-C --case C
python3 -B test_system.py ./retest
```

The test suite uses synthetic fixtures and controlled specialist responses.
The interactive workflow exports prompts and accepts reply files, but the
automated suite is not a fresh model run or a two-person usability test. Use
only public or synthetic data in prototype demonstrations. No output authorizes
a real execution.

## Review

Inspect the short decision briefs for [A](evidence/retest/A-management-brief.txt),
[B](evidence/retest/B-management-brief.txt) and [C](evidence/retest/C-management-brief.txt).
A5 requires two human reviewers independently to locate the current action,
deciding blocker or enabling condition, accountable role, and review time and
trigger in 60 seconds per brief. Record their actual answers and times separately.

The rc1 outcome matrix is [here](evidence/retest/results.json), and the rc0 expiry
failure is preserved [here](evidence/before_fix/results.json). The full submission
and classroom materials stay in the course handoff. This public workspace contains
the runnable candidate, pinned specialists and a compact synthetic evidence set.
See [the pinned TW10 baseline](https://github.com/Sun417-jianbo/special-dark/tree/06da12688f2a407c960798af4c9ab9dd357b8b66/team_integration_workspace/review/tw10_moe_design).
