---
name: feedback_confirmation_must_discriminate
description: "Every verification check must be able to fail when the rival hypothesis is true."
---
<!-- DTG: 202701010128 -->
# A Confirmation Must Be Able to Come Out Negative

Before running any check or writing an `EXPECT` block, finish the sentence:
> *"And if the rival explanation were true, this test would show ___."*

If the answer is blank, the test discriminates nothing. Include a negative control (e.g., an unreferenced decoy file in a load probe) so a pass actually rules out the rival hypothesis.

**Red before green must be red for the right reason.** A new test that fails because the function or flag does not exist yet (an import error, an argparse error) proves nothing about the behaviour; make it fail on the assertion. For a mutation run, first get a green run of the unmutated code in the same copy, then break one guard at a time and expect red.
 A new constructor or function parameter makes every existing test error before it asserts anything; stub only the new parameters so the red run reaches the behaviour. Run mutations with bytecode caching off (`python3 -B`, `PYTHONDONTWRITEBYTECODE=1`) so a re-imported module is really the mutant, and name each test a mutant kills rather than counting failures.

**A test that stubs the unit it claims to test proves only the caller.** Run the real function against a fake just real enough for it (a fake dialog whose `close()` sets its result only when given one), not a stub of the function itself. When two guards protect one property, a mutant of one survives because the other still holds; mutate every guard on the property at once before calling a survivor a test gap.

**A fail-closed gate is calibrated on a case that must PASS.** A gate that cannot even load (an import error) exits non-zero on every input, which looks exactly like "blocked". Run one input it must allow, and read the refusal reason, before taking any block as the rule firing.

**The known-bad set needs degenerate inputs.** A checker tested only on the failures its author imagined passes the odd ones: punctuation-only fields, partial coverage, rows missing a field, mixed runs, empty input. Add those, and send a new gate to a second reviewer before trusting it.

**A red run executes the unguarded act.** Proving a guard red against the old code really performs what the guard will refuse: a probe for "refuse opening an app" opened the app. Aim red probes at a target that does not exist (an invented app or path name), so the unguarded run fails harmlessly.

**Reproduce the literal incident, not its paraphrase.** A ticket's one-line description of a failure is a summary; before fixing, replay the exact command or input from the log or transcript and confirm it fails.

**A check must not be satisfiable by the document that states it.** A step that greps search output for a path (for example `memory/INDEX_method.md`) also matches the step's own document, which quotes that path, so the check passes with the real hit absent. Anchor on the result's own field (the path at the start of a result line), and test the rival: filter the true hit out and expect no match.

**A red suite gates nothing: record its failing names first.** Before any change, record which tests fail and compare names afterwards, not pass and fail counts. A suite red at baseline cannot tell a regression from the old failures.

**Build a parser's fixture from one captured live payload.** A fixture built from what the output is believed to contain certifies its own defect: a fake list that included the envelope's own name made a checker count the database as a tag. Keep the envelope, and check the live count against the checker's total.

**A unit test must not read live state.** A test whose verdict depends on live memory text, script folders, or quota or service state goes red when that state moves, not when the code breaks. Patch the module's path globals to a temporary directory the test builds, and prove the isolation with a mutant.

**A fake that answers instantly hides a timeout.** A new live query can pass every unit test with a fake and still take longer than the command's timeout. Run each new live query once, timed, before commit.

**Before making an absence the evidence, list every producer of the signal.** Grep the code for the address, port or marker and ask whether a rival producer emits it differently. A probe that keeps its own connection to a port made a healthy system fail a socket-absence check. Prefer a positive identity signal. A preflight that prints a value nobody compares is not a check: compare both ends before applying.

**Before asserting that nothing owns or covers X, search the closed items and the history since the last record.** A fix can already have landed outside the item that tracks it.

**A verify command must exercise the changed code and pass on the untouched tree.** Run it once before the change. A command that reads live data failed before any change, and a command that never ran the wrapper proved nothing. Read the script's shebang before choosing a syntax check: `bash -n` on a zsh script fails for the wrong reason.

**Run every mutant a reviewer names before disposing of its findings.** In one review, all three named surviving mutants survived when run, so the findings were real; a finding is disposed of only after its mutant has been run.

**A packet cut by pathspec must carry the full stat.** `git show <hash> -- <paths>` drops the hunks outside the paths. Include each commit's full `--stat` and the pathspec, or a reviewer reports a missing hunk as a collision that `git show --stat` refutes.

**Mutants test the guards you wrote, not the one you never thought of.** A script that deletes files passed all its tests, with every rule killed by a mutant, and a peer review still found three ways to lose data: each was a missing guard, so there was no line to mutate. For a script that deletes or overwrites, list what can change between each check and the act it permits (the file, its parent folder, a new session) and write a test that changes it at that moment. Say "every guard I wrote is tested", never "safe".

**An A/B comparison needs two control arms.** Two versions of a rules text tied at full marks; an arm given no text at all scored nearly as high, because the multiple-choice options gave the answers away. Run one arm without the material and one with a known defect first. If the empty arm scores near the top, discard the question set. Run the arms from a folder outside the workspace, or every arm may load the workspace law.

**Prove a grader fails wrong answers, then read what it failed.** Give it a wrong answer, a random fragment, the input echoed back and one constant answer: graders that passed all of these had ranked models for weeks. A grader can also fail right answers, so read each failed answer against its source before reporting a score; two models failing the same case the same way points at the key. Rerun the grader after any naming change it parses.
**When every right answer is the same answer, a higher score can be bias.** A model given extra evidence went from 9 to 17 right of 30, but all 30 answers were "dismiss", so a prompt that only dismisses more would score as well. Add an arm with unrelated evidence of the same form, and cases whose right answer is the opposite. Count independent causes, not cases, before quoting a p value: those 8 gains came from 2 causes.

**For a tool that merges into or rewrites a record, list every field and line the old text can hold,** and test that each one either survives or is reported as a change. A tool with 32 green tests still dropped values in places no test named.

**A gate's test asserts the literal limit.** A test that takes the limit from the code under test still passes when the limit is doubled.

**Test the input with the item left out.** A record missing from a reply was read as "has none", so the check let it through.

**Clean stored data on read as well as on write.** A new sanitizer does nothing for a cache the previous release wrote. Test with a store written by that release. Run a new time-dependent test under `TZ=UTC` too: a fixture near "now" can pass in one zone and fail in another.
