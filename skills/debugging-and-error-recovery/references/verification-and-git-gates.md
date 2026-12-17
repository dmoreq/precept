# Verification, Git Branch & Anti-Pattern Gates

Execute one decisive check, present proof, and stop without runaway loops.

## 1. The 4-Step Termination Protocol
1. **Check Acceptance Criteria**: Compare the current state strictly against the prompt contract.
2. **Execute One Decisive Verification (or Reuse Prior Proof)**:
   - Reuse passing verification output from the immediately preceding step without re-running.
   - Otherwise run the smallest decisive command:
     - Python: `pytest -n 4 path/to/test.py -k test_name`
     - Rust: `cargo test test_name`
     - Lint: `ruff check <files>`
     - Packaged wheel/archive deletions: verify clean archive contents (`tar -tzf` / `unzip -l`) and smoke-import outside checkout.
     - Installers: test against isolated `HOME` and project dirs; verify idempotence and pre-existing conflict preservation.
3. **Present Decisive Proof**: Status (`PASS` / `FAIL`), scope touched, verification evidence, zero speculative commentary.
   - **A background run is not a reusable proof** if files were edited after launch; re-run in foreground or state staleness plainly.
4. **STOP**: Call no more tools; proceed only to the next unchecked phase in an approved multi-phase plan (`rules/AGENTS.md` §3).

## 2. Git Branch and Commit Verification
1. Inspect `git status --short --branch` before changing branches; preserve existing edits and leave unrelated untracked files unstaged.
2. Identify the true integration target (default branch / MR target), fetch it, and rebase onto it rather than the feature branch's remote ref.
3. Combine feature edits with upstream content on autostash conflicts; verify `git status --short --branch`, `git show --stat --oneline HEAD`, and `git show --check HEAD`.
4. Use `git push --force-with-lease <remote> <branch>` (never plain `--force`) after rebasing a pushed branch.
5. Split multi-commit changes only at import- and typecheck-clean boundaries; never use `--no-verify` if a pre-commit hook rewrites a file (re-stage and retry once).

## 3. Operational Anti-Patterns
- Publishing two mid-series metric corrections across turns — validate the harness and denominator first, then report once.
- Treating a terminal wait timeout as a failure while the child process continues running; inspect its state/logs first.
- Looping on a self-blocked operation (two identical refusals = deadlock; stop and hand the command to the user).
- Publishing metrics from unhashed/non-reproducible derived artifacts or running `pytest` with leaked external `PYTHONPATH`.
- Deleting the shell's current working directory (`getcwd` failure). Anchor scratch files under `.tmp/` or `.scratch/`.

## 4. Subagent Chains
- Load `references/subagent-verification.md` when coordinating implement -> review -> fix chains.
- Load `references/definition-of-done.md` when distinguishing a standing Done bar from task acceptance criteria.
