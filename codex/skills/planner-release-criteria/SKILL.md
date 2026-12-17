---
name: planner-release-criteria
description: Set criteria before planning a build or release review, commissioning independent checks or deciding whether an evaluated system is ready to proceed.
---

Before viewing results, write down the baseline, primary metric and which adverse result would change the release decision.
Label a criterion written after results were seen as retrospective. The planner owns the release decision.

## Build and release reviews

Include these points in the review brief before seeing the results.

1. Identify the precise revision, changed behavior, intended use and the person responsible for release. Separate building an artifact, deploying it for a limited test, and qualifying it for general use.
2. Write the requirement and the outcome that would change the vote. Name the fault conditions the requirement covers and any uncertainty about that scope. If a new concern arises, disclose that its criterion came later and apply it to a fresh check.
3. Identify one valid behavior that a proposed correction must preserve. Include the closest valid boundary case and the observable downstream consequence if it disappears.

Use the same criteria when reconciling reviews. Separate field observations, replay results and injected inputs. Before adopting a blocker or repair, apply the Codex `auditor-claim-review` checks. Preserve dissent, record the planner's disposition separately and specify the result that would change it.

### Vessel only

For Vessel, if pooled AUC improves while Cape Recife worsens, specify whether that loss blocks release, calls for a further check or is an acceptable tradeoff. State what cross-generator result would change the decision.
