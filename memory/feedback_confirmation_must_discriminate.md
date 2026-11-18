---
name: feedback_confirmation_must_discriminate
description: "Every verification check must be able to fail when the rival hypothesis is true."
---
<!-- DTG: 202611180927 -->
# A Confirmation Must Be Able to Come Out Negative

Before running any check or writing an `EXPECT` block, finish the sentence:
> *"And if the rival explanation were true, this test would show ___."*

If the answer is blank, the test discriminates nothing. Include a negative control (e.g., an unreferenced decoy file in a load probe) so a pass actually rules out the rival hypothesis.
