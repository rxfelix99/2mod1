---
name: peer-review
description: "Runs a read-only cross-model Executive Peer Review (2mod mode) against a target artifact via scripts/peer-review.py with the anti-sycophancy gate."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202611180926"
  law: "AGENTS.md §XIII, §XIV"
---
# Executive Peer Review

1. Read `.agents/rules/delegation_law.md` and `reviews/_peer_review_contract.md`.
2. Run `python3 scripts/peer-review.py <artifact_path> --topic <slug>`.
3. Verify the generated review in `reviews_dir` contains non-empty `## VERIFIED` and `## NOT VERIFIED` sections.
4. Resolve every `MATERIAL` finding or surface unverified claims to the Captain before proceeding.
