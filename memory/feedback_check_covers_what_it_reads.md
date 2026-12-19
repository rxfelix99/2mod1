---
name: feedback_check_covers_what_it_reads
description: "A filter covers only its literal values, a scheduler's exit code only the last run, a benchmark only the settings it ran with, git log --since only a stop condition on the walk, and a suite only the tree it reads."
---
<!-- DTG: 202612181619 -->
# A Check Covers Only What It Reads

1. **A status filter covers its literal values.** A writer that adds a new status word (`pending`) is invisible to readers that count `queued`. Before trusting an empty or zero count from a queue, list the distinct status values in the file and compare them with the reader's filter.
2. **A scheduler's exit code covers only the last run.** Earlier runs may have crashed. Read the job's log across the whole window (search for `Traceback` or the error marker), not the last exit code.
3. **A benchmark covers only the settings it ran with.** A setting passed on the benchmark's command line but sent by no caller never reaches production. Before promoting a winner, list every caller, make the arm's settings their default, and re-run the gate through the callers' own default command.

4. **Measure a shape in the format the parser reads.** A human-readable view (a pretty-printed log, a summary table) can differ from the raw form the code parses; a fixture built from the view tests the view.
5. **Before loosening a guard, diff its hits on real data.** List what the guard catches today and which of those the change would let through; a real hazard can hide among the false positives.
6. **`git log --since` stops the walk; it does not filter.** Git stops at the first commit older than the cutoff in its date-ordered walk, so a branch tip with an old committer date hides every commit behind it. A bare DTG-style date matches nothing at all. To select commits in a time window, walk without `--since` and filter the parsed committer dates in code. A non-empty result is evidence; an empty one is not.
7. **A suite checks only the tree it reads.** A host checkout whose overlay pointed the memory test at a copy of the memory directory passed, while the repository's own memory held a broken wikilink that only a clean clone caught. Before committing a memory or documentation change, run the memory check on a fresh clone of the repository.
Related: [[feedback_evidence_scope_vs_claim]], [[feedback_confirmation_must_discriminate]].
