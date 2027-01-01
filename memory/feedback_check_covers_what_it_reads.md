---
name: feedback_check_covers_what_it_reads
description: "A filter covers only its literal values, a scheduler's exit code only the last run, a benchmark only the settings it ran with, git log --since only a stop condition on the walk, and a suite only the tree it reads."
---
<!-- DTG: 202701010128 -->
# A Check Covers Only What It Reads

1. **A status filter covers its literal values.** A writer that adds a new status word (`pending`) is invisible to readers that count `queued`. Before trusting an empty or zero count from a queue, list the distinct status values in the file and compare them with the reader's filter.
2. **A scheduler's exit code covers only the last run.** Earlier runs may have crashed. Read the job's log across the whole window (search for `Traceback` or the error marker), not the last exit code.
3. **A benchmark covers only the settings it ran with.** A setting passed on the benchmark's command line but sent by no caller never reaches production. Before promoting a winner, list every caller, make the arm's settings their default, and re-run the gate through the callers' own default command.

4. **Measure a shape in the format the parser reads.** A human-readable view (a pretty-printed log, a summary table) can differ from the raw form the code parses; a fixture built from the view tests the view.
5. **Before loosening a guard, diff its hits on real data.** List what the guard catches today and which of those the change would let through; a real hazard can hide among the false positives. For any guard change, replay real commands from past sessions through the old and the new version and read every verdict that changed.
6. **`git log --since` stops the walk; it does not filter.** Git stops at the first commit older than the cutoff in its date-ordered walk, so a branch tip with an old committer date hides every commit behind it. A bare DTG-style date matches nothing at all. To select commits in a time window, walk without `--since` and filter the parsed committer dates in code. A non-empty result is evidence; an empty one is not.
7. **A suite checks only the tree it reads.** A host checkout whose overlay pointed the memory test at a copy of the memory directory passed, while the repository's own memory held a broken wikilink that only a clean clone caught. Before committing a memory or documentation change, run the memory check on a fresh clone of the repository.
8. **A suite that writes live state can go falsely green on its second run.** A first run that fails also writes the state file the failing test reads, and the next run passes with no fix. Report a suite green only from a clean copy of the commit (`git archive HEAD | tar -x -C <tmp>`), run there once. A failure count that drops with no fix to explain it is a finding: name each test that left the list and why.
9. **A clean copy is one environment: the one with nothing set.** After the clean-copy run, run the suite once more with the settings a real user would have active (a config overlay, an inherited environment variable), and check that the run wrote nothing outside its sandbox. A test that needs a known environment builds it (`env=` with the keys popped), never inherits it.
10. **Patching a module global does not reach a default argument.** `def f(path=GLOBAL)` binds `GLOBAL` when the function is defined, so a test that patches the global still writes to the live path through the default. Pass every path explicitly from the entry point, or default to `None` and read the global at call time. After any suite that patches paths, read the live state file it guards.
11. **A folder's date does not cover the files inside it.** A folder's modification time changes when an entry is added, removed or renamed, not when a file in it is edited. An age-based clean-up takes the newest file at any depth.
12. **A checker that cleans its input hides what the real reader chokes on.** A comparison that stripped backticks reported a match on records the consumer could not parse. Run the consumer's own parser over the data as well, and report the two counts separately.
13. **A warning to read before overwriting does not protect a hand-written note.** A command that replaced a field erased a person's note, and a written warning failed within the hour, because a skill ran the bare command. Keep hand-written text in its own field, or have the code preserve it.

Related: [[feedback_evidence_scope_vs_claim]], [[feedback_confirmation_must_discriminate]].
