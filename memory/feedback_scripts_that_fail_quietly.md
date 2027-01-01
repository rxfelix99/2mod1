---
name: feedback_scripts_that_fail_quietly
description: "Shell failures set -e does not see (a substitution inside printf or local), an EXIT trap that cannot delete read-only folders, git bundle verify outside a repository, and a macOS launchd job that can open a cloud-storage file by name but not list the folder."
---
<!-- DTG: 202701010143 -->
# Background Scripts That Fail Quietly

1. **`set -e` does not see a failed substitution inside another command.** `printf '%s\n' "$(cmd)"` and `local x=$(cmd)` both exit 0 when `cmd` fails, even under `set -euo pipefail` [measured in bash and zsh]. A backup could write an empty checksum and still print OK. Assign first (`x=$(cmd) || exit 1`), check the value's form, then use it.
2. **A cleanup trap can fail too.** `rm -rf` fails on a tree that holds read-only folders, and under `set -e` that ends the trap early and leaves files behind. In the trap: `set +e`, `chmod -R u+rwX <dir>`, `rm -rf <dir>`, then test that it is gone.
3. **`git bundle verify` needs a repository.** Run it inside one, if only an empty `git init --bare` folder.
4. **macOS: a launchd job can reach its own files in a OneDrive folder by name, but cannot list the folder** [measured on macOS 27, without Full Disk Access; other cloud folders not tested]. A glob there matches nothing, and with `nullglob`, or a loop that skips missing names, no error appears and a pruning loop looks clean. Keep a list of the names the job writes, and act by name.
5. **Test a scheduled job under its scheduler, on real data.** The same script passed in Terminal and failed under launchd, and a synthetic test missed the read-only folders.

Related: [[feedback_shell_and_hook_guards]], [[feedback_removing_files]].
