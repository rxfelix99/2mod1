---
name: feedback_confirmation_must_discriminate
description: "Every verification check must be able to fail when the rival hypothesis is true."
---
<!-- DTG: 202612141428 -->
# A Confirmation Must Be Able to Come Out Negative

Before running any check or writing an `EXPECT` block, finish the sentence:
> *"And if the rival explanation were true, this test would show ___."*

If the answer is blank, the test discriminates nothing. Include a negative control (e.g., an unreferenced decoy file in a load probe) so a pass actually rules out the rival hypothesis.

**Red before green must be red for the right reason.** A new test that fails because the function or flag does not exist yet (an import error, an argparse error) proves nothing about the behaviour; make it fail on the assertion. For a mutation run, first get a green run of the unmutated code in the same copy, then break one guard at a time and expect red.
 A new constructor or function parameter makes every existing test error before it asserts anything; stub only the new parameters so the red run reaches the behaviour. Run mutations with bytecode caching off (`python3 -B`, `PYTHONDONTWRITEBYTECODE=1`) so a re-imported module is really the mutant, and name each test a mutant kills rather than counting failures.

**A test that stubs the unit it claims to test proves only the caller.** Run the real function against a fake just real enough for it (a fake dialog whose `close()` sets its result only when given one), not a stub of the function itself. When two guards protect one property, a mutant of one survives because the other still holds; mutate every guard on the property at once before calling a survivor a test gap.

**A fail-closed gate is calibrated on a case that must PASS.** A gate that cannot even load (an import error) exits non-zero on every input, which looks exactly like "blocked". Run one input it must allow, and read the refusal reason, before taking any block as the rule firing.

**The known-bad set needs degenerate inputs.** A checker tested only on the failures its author imagined passes the odd ones: punctuation-only fields, partial coverage, rows missing a field, mixed runs, empty input. Add those, and send a new gate to a second reviewer before trusting it.

**Reproduce the literal incident, not its paraphrase.** A ticket's one-line description of a failure is a summary; before fixing, replay the exact command or input from the log or transcript and confirm it fails.

**A check must not be satisfiable by the document that states it.** A step that greps search output for a path (for example `memory/INDEX_method.md`) also matches the step's own document, which quotes that path, so the check passes with the real hit absent. Anchor on the result's own field (the path at the start of a result line), and test the rival: filter the true hit out and expect no match.
