---
name: feedback_line_split_must_match_the_producer
description: "A parser that trusts line structure (a diff header, a commit line, a column-0 marker) must split exactly as the producer wrote the lines: git and most CLIs end lines with LF only, but Python text-mode subprocess and str.splitlines() also break on CR and Unicode separators, so content can forge a header. Read bytes, decode, split on LF."
---
<!-- DTG: 202612181619 -->
# A Parser's Line Split Must Match the Producer's

**Rule.** When code decides something from where a line *starts*, split the producer's output exactly as the producer wrote it. git, diff and most Unix tools end a line with LF only. A bare CR inside content is still content.

**Two Python traps, both fail open:**
1. `subprocess.run(..., text=True)` (also `universal_newlines=True` or `encoding=`) converts `\r` and `\r\n` to `\n` before your code sees the text. Splitting on `"\n"` afterwards does not undo it.
2. `str.splitlines()` also breaks on `\r`, `\x0b`, `\x0c`, `\x1c`–`\x1e`, `\x85`, `\u2028` and `\u2029`.

**Remedy:** `proc = subprocess.run(cmd, capture_output=True)` (bytes), then `proc.stdout.decode("utf-8", errors="replace").split("\n")`, dropping one trailing empty element. Test with a committed line `x\r<forged header>` followed by the guarded word, and mutate the code back to `text=True` and to `splitlines()`. Each mutant must fail the test.

**Why this matters.** A history scan excused lines under an allowed folder's diff header. A committed file holding `x\r` followed by a forged `diff --git` line for an allowed path, then the blocked word, passed the gate. The reviewer's proposed fix (`split("\n")`) alone still passed, because text mode had already turned the CR into LF. The fix that held was the byte read.

**How to apply:** any gate, hook or scanner that parses tool output by line role (git log and diff, `ps`, `lsof`, log files) reads bytes and splits on LF. The same applies to a record's own line endings.

Related: [[feedback_confirmation_must_discriminate]], [[reference_leak_gate_exemptions]].
