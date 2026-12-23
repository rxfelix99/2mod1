---
name: reference_leak_gate_exemptions
description: "Leak-gate blocklist exemptions: an @allow clause excuses a hit only in files under the named folder, never commit messages or pathless history lines; any other @allow form fails closed; history is read with separate diff-merges and as bytes."
---
<!-- DTG: 202612221644 -->
# Leak-Gate Exemptions (`@allow`)

- **Syntax:** a blocklist line may end with one or more `@allow <dir>/` clauses: `<pattern> @allow <dir>/ [@allow <dir>/ ...]`. A hit in a file whose repository-relative path starts with an allowed folder is excused. The folder must be relative and end in `/`.
- **Pathless hits are never excused.** A commit message, an author line and any other history line with no file path is always blocked. So a commit message may not name a word that an allowed folder is exempt for, and an excused file outside its folder stays blocked.
- **Fail closed on any other form.** `@allow` is reserved. A line that holds it in any other shape (an empty pattern, a missing folder, a bad folder name, `@allow` inside the pattern) stops the gate with exit code 2. Before this rule was enforced, `word@allow dir/` (no space before the keyword) silently stopped blocking the word, because the whole line became a pattern that matches nothing.
- **Read history as separate diffs and as bytes.** Run `git log --all -p --diff-merges=separate --no-renames --text`: plain `-m` follows the user's `log.diffMerges` setting and can emit combined diffs the parser does not read. Read the output as bytes and split on LF (see [[feedback_line_split_must_match_the_producer]]).
- **History mode reads every local branch.** `--git-history` scans `git log --all`, so a leak on an unreleased branch fails a release of `main` too. To gate what a push of `main` publishes, scan a single-branch clone: `git clone -q --single-branch --branch main . <tmp>`, then `--root <tmp> --git-history`. A leak in a branch's history is fixed in the files by a new commit but stays in history: squash or rewrite that branch before it merges, and run the single-branch gate again before the push.
- **Test the exemption and its rival.** Run a case the exemption must excuse and a case it must not (the same word in a commit message, or in a file outside the folder). Both must give the expected result.

Related: [[feedback_confirmation_must_discriminate]], [[feedback_credential_hygiene]].
