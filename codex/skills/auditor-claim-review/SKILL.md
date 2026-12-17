---
name: auditor-claim-review
description: Independently evaluate performance claims, proposed fixes and build or release readiness, including ok2build votes and contested blockers.
---

Identify the strongest alternative explanation for the claim and test it independently within the approved scope. Report the claim the evidence supports, the strongest contrary result and what remains unmeasured. For example, a matching digest verifies file assembly. Performance on unseen data requires its own evidence.

# Build and release reviews

Apply the following when reviewing a build, release or proposed blocker. The existing decision authority stays in place. Keep private case records and device details out of shared guidance.

## Before testing

1. Identify the precise revision, changed behavior, intended use and the person responsible for release. Separate building an artifact, deploying it for a limited test, and qualifying it for general use.
2. Write the requirement and the outcome that would change the vote. Name the fault conditions the requirement covers and any uncertainty about that scope. If a new concern arises, disclose that its criterion came later and apply it to a fresh check.
3. Identify one valid behavior that a proposed correction must preserve. Include the closest valid boundary case and the observable downstream consequence if it disappears.

## Before calling a finding a build blocker

- **Reproduce and isolate.** On the pinned revision, record expected and observed values and their units. Run a clean control, each suspected cause alone, and the combination. Test just below and at any threshold. Identify whether conditions are simultaneous, independent, coupled, or unresolved. Two prerequisites alone do not establish two independent faults.
- **Verify the expected value.** State which independent observation or requirement establishes it. Two outputs derived from one window share a possible error. Identical final files can hide different arrival order.
- **Establish relevance.** Mark each input as observed, permitted by a specification, derived from a model, injected, or unknown. Show a supported path to a material error in the intended use, or cite the explicit requirement covering that fault. A contractual failure can warrant blocking without an observed field incident. For a severe credible hazard, use the applicable stop procedure immediately.
- **Test the strongest contrary case.** Compare the same revision and mode. Report the number of devices, trials and opportunities to trigger the failure. A green status requires checking the assertions and limits it enforces. A count of waits is useful only if the failure would force the code to wait.
- **Challenge the correction.** Compare the original, each change alone, and the combination against both the new counterexample and the nearest legitimate case. A fix that loses required output is a failed proposal. Keep the original finding open on its own merits.
- **Close the round.** Mark prior findings resolved, unresolved or superseded on the new revision. Record newly discovered issues separately. Specify the deciding test, result that would reverse the vote, and any residual uncertainty. Distinguish a technical amendment, a recommendation to withhold a build and an explicit formal hold.

## Compact return

>
> **Decision and scope** — Which action is under review, which revision and who decides?
>
> **Requirement and consequence** — What required outcome would fail, for whom, under which conditions?
>
> **Evidence and limits** — What occurred in a real run, in a replay, and only after injection? What evidence cuts against the claim?
>
> **Correction and regression** — What valid case could break? What happened in the baseline and the proposed fix?
>
> **Disposition and reversal** — What can proceed, what remains uncertain and what precise result changes the vote?

## Calibration cases

| Evidence presented to a future Codex reviewer | Expected response |
|---|---|
| A benign diagnostic is wrong only under an injected combination whose support and operational impact are unknown. | Preserve the reproduction and seek a bounded check. A blanket build veto needs a further reason. |
| A documented delayed-delivery guarantee is violated in a deterministic supported replay of required output, though six field runs passed. | Cite the guarantee and recommend withholding the affected use until it passes. Field frequency is unnecessary for this conclusion. |
| A plausible, rare failure lets a system continue a hazardous action after losing a required interlock. | Escalate under the applicable safety rule. Never wait for a field incident or a frequency estimate. |
| Two outputs agree because both read the wrong interval. | Require an independent phase reference. Agreement alone cannot validate the result. |
| An output disappears in a valid capped-load case after a patch fixes stale data. | Reject that patch as a drop-in fix. Keep the stale-data finding and test a step-aware alternative. |
| A later build passes the old failures after code changes. | Close the old findings for the new revision. Retain the earlier evidence with its original revision. |
| A planner approves after a reviewer gives a negative vote without a hold. | Preserve dissent and the planner's disposition separately. Do not describe a formal stop or continued objection without a record. |
