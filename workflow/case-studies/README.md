# Workflow Empirical Case-Study Provenance Index

In accordance with `E11` (no bulk data in git) and `E29` / `P24` (WSL bulk datasets and sweep catalogs live on Windows drives), all raw conversation sweep windows, machine-readable episode catalogs (`.jsonl` / `.tsv`), byte-offset transcript verifiers, and `SHA256SUMS` manifests behind `~/AI-management/workflow/` are stored outside git under:

- **Master Archive Root (WSL2):** `/mnt/d/workflow-case-studies/`
- **Cross-Project Registry & Index:** `/mnt/d/workflow-case-studies/INDEX.md` and `/mnt/d/workflow-case-studies/case_studies_registry.tsv` (`SHA256SUMS` verified)

---

## Indexed Case Studies Feeding `workflow/` & Category I Promotions

| Case ID | Project / Domain | Scope Audited | Episodes & Taxonomy | Primary Archive Dossier (Outside Git) | Resulting `AI-management` Additions |
|---|---|---|---|---|---|
| `CS-001` | `sPHENIX` Simulation & Reconstruction Pipelines (`TPC_Sim_Pipeline`, `sim_validation`, `3D_ClusterFindingML`) | `176` multi-brand conversations, `11,793` turns, `941` debate windows, `28` bridge relays | `50` closed episodes (`DEB-001`..`DEB-050`): `44` user-dissatisfaction episodes (`D1`–`D7`) + `43` accepted user insights (`G1`–`G7`) | `/mnt/d/workflow-case-studies/sphenix-conversation-sweep/` (`data/debates/SHA256SUMS` `54/54` `OK`) | 6 Category I mandatory updates (`A1`/`A13`/`A16`/`A28`/`A33`/`A36`/`A37`, `E1`/`E5`/`E7`/`E19`/`E20`/`E23`/`E29`/`E37`/`E38`, `P4`/`P5`/`P14`/`P15`/`P24`/`P34`/`P35`) + `workflow/playbooks/01..06-*.md` + `workflow/checklists/*.md` |
| `CS-002` | `odl20Lite` WSL2-to-M1-Mac Migration & External USB SSD Safe Eject (`agy "odl Committee"` `c841a6cd`) | 4-brand `/home/rog/odl20Lite` inventory (`Claude Code` `6` transcripts, `agy` `c841a6cd` + `07ef0e80`, `Codex` `0`, `Gemini CLI` `0`), lines `3023`–`3216` | `1` multi-push episode (`ODL-DEB-001`): `4` premature hand-back stops (`01:48:33`–`02:01:24`) despite `Windows Admin: True`, resolved autonomously in `47s` after `5` user pushes | `/mnt/d/workflow-case-studies/odl-committee-unmount-20261215/` (`data/SHA256SUMS` `8/8` `OK`, `25/25` raw turn byte-matches) | Category I `A35`/`B40`/`E36`/`P33` (non-interactive host control-plane exhaustion) + WSL2 zero-`sudo` USB safe-eject section in `How_to_Control_Agent_Sessions_WSL.md` + `Playbook 06` §3 |

---

## Adding Future Case Studies (`Vessel Noise`, `e1`–`e11`, HPC/Cloud Campaigns)

1. Store all raw transcript slices, `.jsonl`/`.tsv` episode catalogs, verification scripts, and `SHA256SUMS` under `/mnt/d/workflow-case-studies/<case-slug>/` (`E29`), auditing all 4 AI agent brands uniformly with `~/AI-management/general/rules/brand-neutrality/ai_content_inventory.py` (`E21`) and verifying user quotes with `~/AI-management/general/rules/user-words/user_words.py` (`E33`, `P29`).
2. Promote **only strictly unconditional, task-size-independent invariants** ("always wrong when violated, zero over-engineering risk") to Category I (`general/regulations/` or `general/rules/`).
3. Fold domain-general engineering, statistical, visual, and orchestration heuristics into `workflow/playbooks/01..06-*.md` and `workflow/checklists/*.md`, and add one provenance row to the table above.
