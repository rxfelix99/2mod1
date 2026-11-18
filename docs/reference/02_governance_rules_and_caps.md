<!-- DTG: 202611180935 -->
# Section 2 — Governance Rules and Physical Byte Caps

## 2.1 Shared Law Structure
| Section | Topic | File | Loading |
|---|---|---|---|
| `§I`, `§II` | Identity, Watch, Compression Test, Epistemic Data Access | `AGENTS.md` | Always-on |
| `§V`, `§VI`, `§VI-A` | Architecture, Tags, Naming, DTG Headers | `AGENTS.md` | Always-on |
| `§XIII` | Roleplay & Anti-Sycophancy Override | `.agents/rules/roleplay_law.md` | Always-on |
| `§IV-A`, `§IV-A-1` | Projects & Artifact Storage | `.agents/rules/projects_law.md` | `model_decision` |
| `§IV-A-2`, `§X` | Plan/SBS Contract & Capture Ladder | `.agents/rules/workflow_law.md` | `model_decision` |
| `§VII`–`§IX` | Digests, Version Pins, Docs Policy | `.agents/rules/output_versions_law.md` | `model_decision` |
| `§XIV` | Delegation & Executive Peer Review | `.agents/rules/delegation_law.md` | `model_decision` |

## 2.2 Physical Byte Caps (`wc -c`)
| File / Surface | Cap (Bytes) | Rationale |
|---|---|---|
| `AGENTS.md` | `15,000` | Leaves headroom for `overlay/OVERLAY_LAW.md` |
| `CLAUDE.md` / `GEMINI.md` | `5,000` | Keeps harness bootstraps minimal |
| `.agents/rules/roleplay_law.md` | `5,000` | Always-on in both harnesses |
| `overlay/OVERLAY_LAW.md` | `10,500` | Keeps expanded `GEMINI.md` + includes (`5,000 + 8,000 + 500 + 10,500`) ≤ `24,000 B` |
| `overlay/personality/exec_{a,b}.md` | `8,000` | Single-slot cap per agent |
| `overlay/WATCH.md` | `500` | Single watch marker + sentinel |
| **Combined Always-On Ceiling** | **`55,000`** | Worst-case cap sum = `44,000 B` (~20k-token ceiling) |
| `MEMORY.md` | `17,000` | Router cap |
| `INDEX_*.md` | `24,000` | Per-index cap (`400 B` per bullet) |
