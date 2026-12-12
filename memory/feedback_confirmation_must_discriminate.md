---
name: feedback_confirmation_must_discriminate
description: "Every verification check must be able to fail when the rival hypothesis is true."
---
<!-- DTG: 202612111703 -->
# A Confirmation Must Be Able to Come Out Negative

Before running any check or writing an `EXPECT` block, finish the sentence:
> *"And if the rival explanation were true, this test would show ___."*

If the answer is blank, the test discriminates nothing. Include a negative control (e.g., an unreferenced decoy file in a load probe) so a pass actually rules out the rival hypothesis.

**Red before green must be red for the right reason.** A new test that fails because the function or flag does not exist yet (an import error, an argparse error) proves nothing about the behaviour; make it fail on the assertion. For a mutation run, first get a green run of the unmutated code in the same copy, then break one guard at a time and expect red.

**A check must not be satisfiable by the document that states it.** A step that greps search output for a path (for example `memory/INDEX_method.md`) also matches the step's own document, which quotes that path, so the check passes with the real hit absent. Anchor on the result's own field (the path at the start of a result line), and test the rival: filter the true hit out and expect no match.
