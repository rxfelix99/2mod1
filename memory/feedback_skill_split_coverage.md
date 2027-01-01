---
name: feedback_skill_split_coverage
description: "Before and after splitting a skill into a short body and reference files, measure the saving with the reference reads counted, and run a line-by-line coverage check of the old body; a must-read reference on every run moves its bytes, it does not remove them."
---
<!-- DTG: 202701010128 -->
# Skill Splits: Count the Reads and Check Coverage

1. **A must-read reference is not a saving.** A file the skill tells every run to read moves its bytes into `Read` results instead of the skill load. A census that counts only the skill load overstates the saving. Count the reference reads beside the skill load, and report both.
2. **Split only what runs rarely.** A split pays for reference paths that a typical run does not open. Paths every run reads cost the same bytes in a different place.
3. **Check coverage line by line before any review.** List every non-blank line of the old body that does not appear verbatim in the new body or its references, and judge each one. In a sample of splits, most first drafts dropped at least one instruction (a rule about what not to write, a continuation case, a tool to call), and most overran the size budget. The check narrows the peer review; it does not replace it, because reviewers still found dropped lines after it passed.
4. **Keep the skill body terse.** The body is re-read on every invocation, so every line in it is a recurring cost.
5. **Reformatting saves little.** Rewriting a law file in a tighter keyed form, with every rule kept, saved about 10% of its tokens. A first draft that saved three times as much had dropped rules. Measure tokens, not bytes, and treat a much larger saving as a sign of lost content.
6. **Read why a line is there before you cut it.** `git log -S'<phrase>' --oneline -- <file>` shows the commit that added it. One trim removed a prohibition that a review had restored minutes earlier. In a trim, mark each listed line kept, moved (name the file) or cut on purpose.
7. **Replay the final text after the last trim.** A trim changes behaviour as a feature does. Give the finished text to fresh agents on past cases, and run the hardest case twice.
8. **A size cap that no script checks regrows.** Two skills passed their cap within two weeks, through ordinary feature commits. Put the cap in a check that fails.
9. **A new step must reach every mode.** When a skill gains a step, search its references for lists of step numbers, and put every mode file in the review packet.
