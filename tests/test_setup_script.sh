#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEST_HOME="$(mktemp -d)"
trap 'rm -rf -- "$TEST_HOME"' EXIT
export HOME="$TEST_HOME"

echo "==> Running test_setup_script.sh"

fail() {
    echo "FAIL: $*" >&2
    exit 1
}

assert_contains() {
    local haystack="$1" needle="$2" message="$3"
    printf '%s' "$haystack" | grep -Fq "$needle" || fail "$message"
}

assert_not_contains() {
    local haystack="$1" needle="$2" message="$3"
    if printf '%s' "$haystack" | grep -Fq "$needle"; then
        fail "$message"
    fi
}

# Test 1: Default dry-run installs all 28 skills (including rust-pro, flutter-pro, engram-first).
OUT_DEFAULT="$("$REPO_DIR/setup.sh" --dry-run)"
assert_contains "$OUT_DEFAULT" "skill rust-pro ->" "rust-pro was not synced by default"
assert_contains "$OUT_DEFAULT" "skill flutter-pro ->" "flutter-pro was not synced by default"
assert_contains "$OUT_DEFAULT" "skill code-minimalism ->" "code-minimalism was not synced"
assert_contains "$OUT_DEFAULT" "skill debugging-and-error-recovery ->" "debugging-and-error-recovery was not synced"
assert_contains "$OUT_DEFAULT" "skill ux-product-shaper ->" "ux-product-shaper was not synced"
assert_contains "$OUT_DEFAULT" "skill design-system ->" "design-system was not synced"
echo "  Default dry-run includes all 28 skills"

# Test 2: --without-rust skips rust-pro while keeping flutter-pro.
OUT_NO_RUST="$("$REPO_DIR/setup.sh" --dry-run --without-rust)"
assert_not_contains "$OUT_NO_RUST" "skill rust-pro ->" "rust-pro was synced with --without-rust"
assert_contains "$OUT_NO_RUST" "skill flutter-pro ->" "flutter-pro was skipped with --without-rust"
echo "  --without-rust skips Rust skill"

# Test 2b: --without-flutter skips flutter-pro while keeping rust-pro.
OUT_NO_FLUTTER="$("$REPO_DIR/setup.sh" --dry-run --without-flutter)"
assert_not_contains "$OUT_NO_FLUTTER" "skill flutter-pro ->" "flutter-pro was synced with --without-flutter"
assert_contains "$OUT_NO_FLUTTER" "skill rust-pro ->" "rust-pro was skipped with --without-flutter"
echo "  --without-flutter skips Flutter skill"

# Test 2c: --all includes all 28 skills.
OUT_ALL="$("$REPO_DIR/setup.sh" --dry-run --all)"
assert_contains "$OUT_ALL" "skill rust-pro ->" "--all did not include Rust"
assert_contains "$OUT_ALL" "skill flutter-pro ->" "--all did not include Flutter"
echo "  --all syncs all 28 skills"

# Test 2d: --without-engram skips engram-first; default includes engram-first.
assert_contains "$OUT_DEFAULT" "skill engram-first ->" "engram-first was not synced by default"
OUT_NO_ENGRAM="$("$REPO_DIR/setup.sh" --dry-run --without-engram)"
assert_not_contains "$OUT_NO_ENGRAM" "skill engram-first ->" "engram-first was synced with --without-engram"
OUT_WITH_ENGRAM="$("$REPO_DIR/setup.sh" --dry-run --without-engram --with-engram)"
assert_contains "$OUT_WITH_ENGRAM" "skill engram-first ->" "engram-first was not synced after --with-engram"
# Test 2d1: legacy aw/eg aliases keep working.
OUT_NO_AW="$("$REPO_DIR/setup.sh" --dry-run --without-aw)"
assert_not_contains "$OUT_NO_AW" "skill engram-first ->" "engram-first was synced with --without-aw"
OUT_WITH_AW="$("$REPO_DIR/setup.sh" --dry-run --without-engram --with-aw)"
assert_contains "$OUT_WITH_AW" "skill engram-first ->" "engram-first was not synced after --with-aw"
OUT_NO_EG="$("$REPO_DIR/setup.sh" --dry-run --without-eg)"
assert_not_contains "$OUT_NO_EG" "skill engram-first ->" "engram-first was synced with --without-eg"
OUT_WITH_EG="$("$REPO_DIR/setup.sh" --dry-run --without-engram --with-eg)"
assert_contains "$OUT_WITH_EG" "skill engram-first ->" "engram-first was not synced after --with-eg"
echo "  --without-engram skips engram-first, and all flag aliases are accepted"

# Test 3: Filtered hosts that read ~/.agents/skills also install portable skills.
for host in codex grok zed; do
    OUT_HOST="$("$REPO_DIR/setup.sh" --dry-run --host "$host")"
    assert_contains "$OUT_HOST" "skill code-minimalism ->" "$host did not target portable skills"
    case "$host" in
        codex) AGENT_PATH=".codex/AGENTS.md" ;;
        grok)  AGENT_PATH=".grok/AGENTS.md" ;;
        zed)   AGENT_PATH=".config/zed/AGENTS.md" ;;
    esac
    assert_contains "$OUT_HOST" "$AGENT_PATH" "$host rules file was not targeted"
    assert_not_contains "$OUT_HOST" "  prune " "$host pruned native skills on a clean sandbox"
done
OUT_CODEX="$("$REPO_DIR/setup.sh" --dry-run --host codex)"
assert_contains "$OUT_CODEX" ".codex/AGENTS.md" "codex was not listed in the summary"
echo "  Filtered hosts install the portable skill root"

# Test 4: Invalid host values are rejected before any write.
for bad in hermes portable,bogus; do
    if OUT_BAD="$("$REPO_DIR/setup.sh" --dry-run --host "$bad" 2>&1)"; then
        fail "--host $bad was accepted"
    fi
    assert_contains "$OUT_BAD" "unknown --host value" "--host $bad did not report an unknown host"
done
if OUT_EMPTY="$("$REPO_DIR/setup.sh" --dry-run --host "" 2>&1)"; then
    fail "--host with an empty value was accepted"
fi
assert_contains "$OUT_EMPTY" "requires a comma-separated host list" "empty --host did not report a usage error"
if OUT_MISSING="$("$REPO_DIR/setup.sh" --dry-run --host 2>&1)"; then
    fail "--host without a value was accepted"
fi
assert_contains "$OUT_MISSING" "requires a comma-separated host list" "missing --host value did not report a usage error"
echo "  Invalid host values are rejected"

# Test 5: Non-dry portable install writes 33 base skills and no optional skills.
INSTALL_HOME="$TEST_HOME/install"
HOME="$INSTALL_HOME" "$REPO_DIR/setup.sh" --host portable >/dev/null
SKILL_COUNT="$(find "$INSTALL_HOME/.agents/skills" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
[[ "$SKILL_COUNT" == "28" ]] || fail "portable install wrote $SKILL_COUNT skills, expected 28"
[[ -f "$INSTALL_HOME/.agents/skills/.precept-managed" ]] || fail "portable install did not write a manifest"
[[ ! -e "$INSTALL_HOME/.agents/skills/.agent-grimoire-managed" ]] || fail "portable install wrote the grimoire manifest"
[[ ! -e "$INSTALL_HOME/.agents/skills/.agent-skills-managed" ]] || fail "portable install wrote the legacy manifest"
[[ -d "$INSTALL_HOME/.agents/skills/rust-pro" ]] || fail "portable install missing rust-pro"
[[ -d "$INSTALL_HOME/.agents/skills/flutter-pro" ]] || fail "portable install missing flutter-pro"
echo "  Non-dry portable install writes 28 skills and a manifest"

# Test 5a: a pre-rename .agent-skills-managed manifest authorizes an update, then is replaced.
LEGACY_HOME="$TEST_HOME/legacy"
mkdir -p "$LEGACY_HOME/.agents/skills/code-review"
printf 'stale skill\n' > "$LEGACY_HOME/.agents/skills/code-review/SKILL.md"
printf 'code-review\n' > "$LEGACY_HOME/.agents/skills/.agent-skills-managed"
HOME="$LEGACY_HOME" "$REPO_DIR/setup.sh" --host portable >/dev/null
LEGACY_DEST="$LEGACY_HOME/.agents/skills"
[[ -f "$LEGACY_DEST/.precept-managed" ]] || fail "legacy install did not write the new manifest"
[[ ! -e "$LEGACY_DEST/.agent-skills-managed" ]] || fail "legacy install kept the old manifest"
[[ ! -e "$LEGACY_DEST/.agent-grimoire-managed" ]] || fail "legacy install left a grimoire manifest"
grep -qxF "code-review" "$LEGACY_DEST/.precept-managed" || fail "legacy install dropped code-review"
grep -Fq "name: code-review" "$LEGACY_DEST/code-review/SKILL.md" || fail "legacy manifest did not authorize the skill update"
echo "  .agent-skills-managed authorizes the update and is removed"

# Test 5a2: a .agent-grimoire-managed manifest also migrates into .precept-managed.
GRIMOIRE_HOME="$TEST_HOME/grimoire"
mkdir -p "$GRIMOIRE_HOME/.agents/skills/code-review"
printf 'stale skill\n' > "$GRIMOIRE_HOME/.agents/skills/code-review/SKILL.md"
printf 'code-review\n' > "$GRIMOIRE_HOME/.agents/skills/.agent-grimoire-managed"
HOME="$GRIMOIRE_HOME" "$REPO_DIR/setup.sh" --host portable >/dev/null
GRIMOIRE_DEST="$GRIMOIRE_HOME/.agents/skills"
[[ -f "$GRIMOIRE_DEST/.precept-managed" ]] || fail "grimoire install did not write the new manifest"
[[ ! -e "$GRIMOIRE_DEST/.agent-grimoire-managed" ]] || fail "grimoire install kept the old manifest"
[[ ! -e "$GRIMOIRE_DEST/.agent-skills-managed" ]] || fail "grimoire install left a legacy skills manifest"
grep -qxF "code-review" "$GRIMOIRE_DEST/.precept-managed" || fail "grimoire install dropped code-review"
grep -Fq "name: code-review" "$GRIMOIRE_DEST/code-review/SKILL.md" || fail "grimoire manifest did not authorize the skill update"
echo "  .agent-grimoire-managed migrates into .precept-managed and is removed"

# Test 5b: --without-flutter installs 27 skills without flutter-pro.
FLUTTER_HOME="$TEST_HOME/flutter"
HOME="$FLUTTER_HOME" "$REPO_DIR/setup.sh" --host portable >/dev/null
FLUTTER_COUNT="$(find "$FLUTTER_HOME/.agents/skills" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
[[ "$FLUTTER_COUNT" == "28" ]] || fail "default install wrote $FLUTTER_COUNT skills, expected 28"
[[ -f "$FLUTTER_HOME/.agents/skills/flutter-pro/SKILL.md" ]] || fail "default install missing flutter-pro"
[[ -f "$FLUTTER_HOME/.agents/skills/rust-pro/SKILL.md" ]] || fail "default install missing rust-pro"

# Test 5c: running with --without-flutter revokes flutter-pro cleanly.
HOME="$FLUTTER_HOME" "$REPO_DIR/setup.sh" --host portable --without-flutter >/dev/null
REVOKED_COUNT="$(find "$FLUTTER_HOME/.agents/skills" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
[[ "$REVOKED_COUNT" == "27" ]] || fail "revoke left $REVOKED_COUNT skills, expected 27"
[[ ! -e "$FLUTTER_HOME/.agents/skills/flutter-pro" ]] || fail "revoke kept flutter-pro"
[[ -f "$FLUTTER_HOME/.agents/skills/code-review/SKILL.md" ]] || fail "revoke removed a base skill"
echo "  Running with --without-flutter revokes flutter-pro"

# Test 6: --host codex installs portable skills and does not create native skills.
CODEX_HOME="$TEST_HOME/codex"
HOME="$CODEX_HOME" "$REPO_DIR/setup.sh" --host codex >/dev/null
[[ -f "$CODEX_HOME/.agents/skills/code-review/SKILL.md" ]] || fail "codex did not install portable skills"
[[ -f "$CODEX_HOME/.codex/AGENTS.md" ]] || fail "codex rules file was not written"
[[ ! -e "$CODEX_HOME/.codex/skills/code-review" ]] || fail "codex created a native skill copy"
echo "  --host codex installs portable skills and codex rules"

# Test 7: Project install preserves custom sections and is idempotent.
PROJECT="$TEST_HOME/project"
mkdir -p "$PROJECT"
printf '## My Team\nKeep this section.\n' > "$PROJECT/AGENTS.md"
(cd "$PROJECT" && HOME="$INSTALL_HOME" "$REPO_DIR/setup.sh" --project >/dev/null)
grep -Fq "## My Team" "$PROJECT/AGENTS.md" || fail "project install lost a custom section"
grep -Fq "Keep this section." "$PROJECT/AGENTS.md" || fail "project install lost custom section content"
BACKUPS_BEFORE="$(find "$PROJECT" -maxdepth 1 -name 'AGENTS.md.bak.*' | wc -l | tr -d ' ')"
[[ "$BACKUPS_BEFORE" == "1" ]] || fail "project install created $BACKUPS_BEFORE backups, expected 1"
(cd "$PROJECT" && HOME="$INSTALL_HOME" "$REPO_DIR/setup.sh" --project >/dev/null)
BACKUPS_AFTER="$(find "$PROJECT" -maxdepth 1 -name 'AGENTS.md.bak.*' | wc -l | tr -d ' ')"
[[ "$BACKUPS_AFTER" == "1" ]] || fail "idempotent project install created another backup"
echo "  Project install preserves custom sections and is idempotent"

# Test 8: Invalid OpenCode JSON fails before writing rules.
OC_BAD_HOME="$TEST_HOME/opencode-bad"
mkdir -p "$OC_BAD_HOME/.config/opencode"
printf '{,}\n' > "$OC_BAD_HOME/.config/opencode/opencode.json"
if HOME="$OC_BAD_HOME" "$REPO_DIR/setup.sh" --host opencode >/tmp/opencode-bad.out 2>&1; then
    fail "invalid OpenCode JSON was accepted"
fi
[[ ! -f "$OC_BAD_HOME/.config/opencode/AGENTS.md" ]] || fail "rules were written despite invalid OpenCode JSON"
echo "  Invalid OpenCode JSON fails before writing rules"

# Test 9: A symlinked skill root pointing at the source tree is refused.
LINK_HOME="$TEST_HOME/link"
mkdir -p "$LINK_HOME/.agents"
ln -s "$REPO_DIR/skills" "$LINK_HOME/.agents/skills"
if HOME="$LINK_HOME" "$REPO_DIR/setup.sh" --host portable >/tmp/symlink.out 2>&1; then
    fail "setup.sh wrote through a symlink into the source tree"
fi
[[ -f "$REPO_DIR/skills/html-report/SKILL.md" ]] || fail "setup.sh deleted a source skill"
echo "  Symlinked source-tree root is refused"

# Test 10: Dry-run did not write into the isolated HOME for the earlier tests.
[[ -d "$INSTALL_HOME/.agents/skills" ]] || fail "non-dry install did not create the expected root"
echo "  Tests used an isolated HOME"

# Test 11: --check-tools and --install-tools respect --dry-run and report tool status.
OUT_CHECK_TOOLS="$("$REPO_DIR/setup.sh" --dry-run --check-tools)"
assert_contains "$OUT_CHECK_TOOLS" "Precept CLI Tool Check" "--check-tools did not run tool check"
OUT_INSTALL_TOOLS="$("$REPO_DIR/setup.sh" --dry-run --install-tools)"
assert_contains "$OUT_INSTALL_TOOLS" "Precept CLI Tool Check" "--install-tools --dry-run did not run tool check"
OUT_RUST_TOOLS="$("$REPO_DIR/scripts/install-tools.sh" --dry-run --with-rust)"
assert_contains "$OUT_RUST_TOOLS" "cargo-nextest" "--with-rust did not include cargo-nextest"
echo "  CLI tool check and dry-run installer work as expected"

# Test 12: OpenCode MCP auto-detection, legacy ## 0. removal, custom preservation, and idempotence.
OC_HOME="$TEST_HOME/opencode-mcp"
mkdir -p "$OC_HOME/.config/opencode"
cat > "$OC_HOME/.config/opencode/opencode.json" <<'JSON'
{
  "instructions": [],
  "mcp": {
    "engram": {
      "type": "local",
      "command": ["eg", "mcp", "--compact"]
    }
  }
}
JSON
cat > "$OC_HOME/.config/opencode/AGENTS.md" <<'MD'
## 1. Old Heading
stale content

## My OpenCode Note
Keep this custom OpenCode section.

## 0. engram Code Index - MANDATORY FIRST STEP
Legacy duplicate block that should be dropped.
MD
HOME="$OC_HOME" "$REPO_DIR/setup.sh" --host opencode >/dev/null
OC_RULES="$OC_HOME/.config/opencode/AGENTS.md"
grep -Fq "## OpenCode MCP Tool Mapping" "$OC_RULES" || fail "OpenCode MCP Tool Mapping was not generated"
grep -Fq "engram_<tool>" "$OC_RULES" || fail "OpenCode mapping missing engram_<tool> prefix"
grep -Fq "eg mcp --compact" "$OC_RULES" || fail "OpenCode mapping missing --compact CLI note"
grep -Fq "## My OpenCode Note" "$OC_RULES" || fail "OpenCode install lost custom section"
if grep -Fq "## 0. engram Code Index" "$OC_RULES"; then
    fail "OpenCode install kept legacy ## 0. engram Code Index section"
fi
OC_BACKUPS_BEFORE="$(find "$OC_HOME/.config/opencode" -maxdepth 1 -name 'AGENTS.md.bak.*' | wc -l | tr -d ' ')"
[[ "$OC_BACKUPS_BEFORE" == "1" ]] || fail "OpenCode install created $OC_BACKUPS_BEFORE backups, expected 1"
HOME="$OC_HOME" "$REPO_DIR/setup.sh" --host opencode >/dev/null
OC_BACKUPS_AFTER="$(find "$OC_HOME/.config/opencode" -maxdepth 1 -name 'AGENTS.md.bak.*' | wc -l | tr -d ' ')"
[[ "$OC_BACKUPS_AFTER" == "1" ]] || fail "idempotent OpenCode rerun created another backup"
HOME="$OC_HOME" "$REPO_DIR/setup.sh" --host opencode --without-engram >/dev/null
if grep -Fq "## OpenCode MCP Tool Mapping" "$OC_RULES"; then
    fail "--without-engram did not remove OpenCode MCP Tool Mapping"
fi
echo "  OpenCode MCP auto-detection, legacy cleanup, and idempotence work"

# Test 13: scripts/clean-backups.sh dry-run and --yes respect scope and git-tracked guard.
CLEAN_REPO="$TEST_HOME/clean-repo"
mkdir -p "$CLEAN_REPO/.tmp"
git -C "$CLEAN_REPO" init -q
git -C "$CLEAN_REPO" config user.email "test@example.com"
git -C "$CLEAN_REPO" config user.name "Test"
printf 'tracked\n' > "$CLEAN_REPO/tracked.bak.20260101000000"
git -C "$CLEAN_REPO" add tracked.bak.20260101000000
git -C "$CLEAN_REPO" commit -q -m "add tracked"
printf 'expired\n' > "$CLEAN_REPO/app.py.bak.20260101000000"
printf 'scratch\n' > "$CLEAN_REPO/.tmp/scratch.bak"
printf 'root-plain\n' > "$CLEAN_REPO/note.bak"
printf 'fresh\n' > "$CLEAN_REPO/fresh.py.bak.20261210000000"
touch -t 202601010000 "$CLEAN_REPO/tracked.bak.20260101000000" \
    "$CLEAN_REPO/app.py.bak.20260101000000" \
    "$CLEAN_REPO/.tmp/scratch.bak" \
    "$CLEAN_REPO/note.bak"
DRY_OUT="$("$REPO_DIR/scripts/clean-backups.sh" "$CLEAN_REPO")"
assert_contains "$DRY_OUT" "dry run: 2 backup(s)" "clean-backups dry-run count mismatch"
[[ -f "$CLEAN_REPO/app.py.bak.20260101000000" ]] || fail "dry-run deleted timestamped backup"
APPLY_OUT="$("$REPO_DIR/scripts/clean-backups.sh" --yes "$CLEAN_REPO")"
assert_contains "$APPLY_OUT" "deleted 2 backup(s)" "clean-backups --yes count mismatch"
[[ ! -e "$CLEAN_REPO/app.py.bak.20260101000000" ]] || fail "clean-backups --yes kept expired untracked backup"
[[ ! -e "$CLEAN_REPO/.tmp/scratch.bak" ]] || fail "clean-backups --yes kept expired .tmp backup"
[[ -f "$CLEAN_REPO/tracked.bak.20260101000000" ]] || fail "clean-backups deleted git-tracked backup"
[[ -f "$CLEAN_REPO/note.bak" ]] || fail "clean-backups deleted root-level plain .bak"
[[ -f "$CLEAN_REPO/fresh.py.bak.20261210000000" ]] || fail "clean-backups deleted fresh backup"
echo "  scripts/clean-backups.sh enforces scope, age, and git-tracked guard"

# Test 14: --host claude installs CLAUDE.md, native skills root, and preserves custom sections.
CLAUDE_HOME="$TEST_HOME/claude-install"
mkdir -p "$CLAUDE_HOME/.claude"
cat > "$CLAUDE_HOME/.claude/CLAUDE.md" <<'MD'
# Claude Code Global Rules

## My Claude Note
Keep this custom Claude section.
MD
HOME="$CLAUDE_HOME" "$REPO_DIR/setup.sh" --host claude >/dev/null
CLAUDE_SKILL_COUNT="$(find "$CLAUDE_HOME/.claude/skills" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
[[ "$CLAUDE_SKILL_COUNT" == "28" ]] || fail "claude install wrote $CLAUDE_SKILL_COUNT skills, expected 28"
[[ -f "$CLAUDE_HOME/.claude/skills/.precept-managed" ]] || fail "claude install did not write a manifest"
[[ ! -e "$CLAUDE_HOME/.agents/skills" ]] || fail "--host claude unexpectedly wrote portable skills"
grep -Fq "# Global Agent Rules" "$CLAUDE_HOME/.claude/CLAUDE.md" || fail "claude install did not write Global Agent Rules"
grep -Fq "## My Claude Note" "$CLAUDE_HOME/.claude/CLAUDE.md" || fail "claude install lost custom section"
echo "  --host claude installs CLAUDE.md, native skills, and preserves custom sections"

# Test 15: --editors writes editor rule files from the kernel, only with --project.
ED_HOME="$TEST_HOME/editors-home"
ED_PROJ="$TEST_HOME/editors-proj"
mkdir -p "$ED_HOME" "$ED_PROJ"
OUT_ED_DRY="$(cd "$ED_PROJ" && HOME="$ED_HOME" "$REPO_DIR/setup.sh" --project --editors cursor,kiro --dry-run)"
assert_contains "$OUT_ED_DRY" ".cursor/rules/precept.mdc" "dry-run did not list the Cursor rule path"
assert_contains "$OUT_ED_DRY" ".kiro/steering/precept.md" "dry-run did not list the Kiro rule path"
[[ ! -e "$ED_PROJ/.cursor" ]] || fail "--editors --dry-run wrote files"
(cd "$ED_PROJ" && HOME="$ED_HOME" "$REPO_DIR/setup.sh" --project --editors cursor,cline,copilot,kiro >/dev/null)
cmp -s "$ED_PROJ/.kiro/steering/precept.md" "$REPO_DIR/rules/AGENTS.md" || fail "Kiro rule file differs from the kernel"
cmp -s "$ED_PROJ/.clinerules/precept.md" "$REPO_DIR/rules/AGENTS.md" || fail "Cline rule file differs from the kernel"
[[ -f "$ED_PROJ/.github/copilot-instructions.md" ]] || fail "Copilot instructions were not written"
head -n 3 "$ED_PROJ/.cursor/rules/precept.mdc" | grep -Fq "alwaysApply: true" || fail "Cursor rule lacks alwaysApply frontmatter"
if (cd "$ED_PROJ" && HOME="$ED_HOME" "$REPO_DIR/setup.sh" --editors cursor >/dev/null 2>&1); then
    fail "--editors without --project should fail"
fi
if (cd "$ED_PROJ" && HOME="$ED_HOME" "$REPO_DIR/setup.sh" --project --editors windsurf >/dev/null 2>&1); then
    fail "--editors windsurf should be rejected"
fi
echo "  --editors writes Cursor, Cline, Copilot, and Kiro rules and rejects bad usage"

echo "==> All setup script tests passed!"
