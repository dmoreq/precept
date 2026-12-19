#!/usr/bin/env bash
# Sync Precept rules and skills to Antigravity, Claude Code, Grok Build, OpenCode, Codex, Zed, and ZCode.
# Default: user-global, installs all 28 skills. See --help.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RULES_FILE="$REPO_DIR/rules/AGENTS.md"
SKILLS_DIR="$REPO_DIR/skills"
MANIFEST_NAME=".precept-managed"
LEGACY_MANIFEST_NAMES=(".agent-grimoire-managed" ".agent-skills-managed")

SCOPE="user"          # user | project
MODE="copy"           # copy | link
DRY_RUN=false
FORCE=false
MIRROR_NATIVE=false   # also copy skills into native host dirs (duplicates ~/.agents)
HOSTS_FILTER=""       # empty = auto-detect
HOSTS_FILTER_SET=false
SUPPORTED_HOSTS=("portable" "antigravity" "claude" "grok" "opencode" "codex" "zed" "zcode")
EDITORS_FILTER=""     # project scope only: editor rule files to generate from rules/AGENTS.md
# Windsurf is not supported: its rule file cap (12,000 chars) is below the kernel size.
SUPPORTED_EDITORS=("cursor" "cline" "copilot" "kiro")
WITH_RUST=true        # include Rust skill (rust-pro) by default
WITH_FLUTTER=true     # include Flutter/Dart skill (flutter-pro) by default
WITH_ENGRAM=true      # include engram-first skill by default
CHECK_TOOLS=false     # opt-in CLI tool status check
INSTALL_TOOLS=false   # opt-in CLI tool installation

# Rust skill controlled by --with-rust / --without-rust
RUST_SKILLS=("rust-pro")

# Flutter/Dart skill controlled by --with-flutter / --without-flutter
FLUTTER_SKILLS=("flutter-pro")

usage() {
    cat <<'EOF'
Usage: ./setup.sh [options]

Install this repo's rules (AGENTS.md) and skills to coding agents.

Options:
  --project          Install into the current directory (.agents/skills, AGENTS.md)
  --user             Install user-global (default)
  --editors LIST     With --project: also write rules for editors: cursor,cline,copilot,kiro
                     (.cursor/rules/precept.mdc, .clinerules/precept.md,
                      .github/copilot-instructions.md, .kiro/steering/precept.md)
  --host LIST       Comma-separated: antigravity,claude,grok,opencode,codex,zed,zcode,portable
                     Default: portable + antigravity always; claude/grok/opencode/codex/zed/zcode if detected
  --with-rust        Include Rust skill (rust-pro). Default: enabled.
  --without-rust     Skip Rust skill.
  --with-flutter     Include Flutter/Dart skill (flutter-pro). Default: enabled.
  --without-flutter  Skip Flutter/Dart skill.
  --with-engram      Include engram-first skill (default).
  --without-engram   Skip engram-first skill (for environments without eg).
  --all              Include Rust, Flutter/Dart, and Engram skills (all 28; same as default).
  --link             Symlink skill folders from this repo (dev). Default is copy.
  --mirror-native    Also copy skills into native host dirs (duplicates ~/.agents/skills; for old hosts)
  --check-tools      Check status of recommended CLI tools after sync (offline)
  --install-tools    Install missing recommended CLI tools via Homebrew after sync
  --force            Replace unmanaged same-name skill dirs and create host dirs even if the product is not detected
  --dry-run          Print destinations; do not write
  -h, --help         Show this help

Canonical skill path (all modern hosts scan it):
  ~/.agents/skills/<name>/SKILL.md

Native extras (hosts that do not reliably use ~/.agents/skills):
  Antigravity IDE    ~/.gemini/config/skills
  Antigravity CLI    ~/.gemini/antigravity-cli/skills
  Claude Code        ~/.claude/skills (rules: ~/.claude/CLAUDE.md)
  ZCode Desktop      ~/.zcode/skills (rules: ~/.zcode/AGENTS.md)
EOF
}

log() { printf '%s\n' "$*"; }

have_cmd() { command -v "$1" >/dev/null 2>&1; }

detected_antigravity() {
    [[ -d "$HOME/.gemini" ]] || have_cmd agy || have_cmd gemini || have_cmd antigravity
}

detected_claude() {
    [[ -d "$HOME/.claude" ]] || have_cmd claude
}

detected_grok() {
    [[ -d "$HOME/.grok" ]] || have_cmd grok
}

detected_opencode() {
    [[ -d "$HOME/.config/opencode" ]] || [[ -d "$HOME/.opencode" ]] || have_cmd opencode
}

detected_codex() {
    [[ -d "$HOME/.codex" ]] || have_cmd codex || [[ -d "/Applications/ChatGPT.app/Contents/Resources/codex-cli" ]]
}

detected_zed() {
    [[ -d "$HOME/.config/zed" ]] || have_cmd zed || [[ -d "/Applications/Zed.app" ]]
}

detected_zcode() {
    [[ -d "$HOME/.zcode" ]] || [[ -d "/Applications/ZCode.app" ]]
}

is_rust_skill() {
    local name="$1"
    for r in "${RUST_SKILLS[@]}"; do
        [[ "$name" == "$r" ]] && return 0
    done
    return 1
}

is_flutter_skill() {
    local name="$1"
    for f in "${FLUTTER_SKILLS[@]}"; do
        [[ "$name" == "$f" ]] && return 0
    done
    return 1
}

is_engram_skill() {
    [[ "$1" == "engram-first" ]]
}

should_skip_skill() {
    local name="$1"
    if ! $WITH_RUST && is_rust_skill "$name"; then
        return 0
    fi
    if ! $WITH_FLUTTER && is_flutter_skill "$name"; then
        return 0
    fi
    if ! $WITH_ENGRAM && is_engram_skill "$name"; then
        return 0
    fi
    return 1
}

host_wanted() {
    local name="$1"
    if $HOSTS_FILTER_SET; then
        case ",$HOSTS_FILTER," in
            *",$name,"*) return 0 ;;
        esac
        # These hosts read ~/.agents/skills and have no native skill root.
        if [[ "$name" == "portable" ]]; then
            case ",$HOSTS_FILTER," in
                *",grok,"*|*",opencode,"*|*",codex,"*|*",zed,"*) return 0 ;;
            esac
        fi
        return 1
    fi
    case "$name" in
        portable|antigravity) return 0 ;;
        claude)   detected_claude || $FORCE ;;
        grok)     detected_grok || $FORCE ;;
        opencode) detected_opencode || $FORCE ;;
        codex)    detected_codex || $FORCE ;;
        zed)      detected_zed || $FORCE ;;
        zcode)    detected_zcode || $FORCE ;;
        *)        return 1 ;;
    esac
}

# Resolve a path, including a symlink target, without requiring the file to exist.
resolve_path() {
    local path="$1"
    if [[ -e "$path" || -L "$path" ]]; then
        python3 - "$path" <<'PY'
import pathlib, sys
print(pathlib.Path(sys.argv[1]).resolve())
PY
        return 0
    fi
    local parent
    parent="$(dirname "$path")"
    if [[ -d "$parent" ]]; then
        printf '%s/%s\n' "$(cd "$parent" && pwd -P)" "$(basename "$path")"
    else
        printf '%s\n' "$path"
    fi
}

assert_not_source_tree() {
    local dest="$1"
    [[ -e "$dest" || -L "$dest" ]] || return 0
    local dest_real repo_real
    dest_real="$(resolve_path "$dest")"
    repo_real="$(cd "$SKILLS_DIR" && pwd -P)"
    case "$dest_real/" in
        "$repo_real"/*)
            log "ERROR: refusing to write into the source tree: $dest_real"
            exit 1
            ;;
    esac
}

manifest_has() {
    local manifest="$1" name="$2"
    [[ -f "$manifest" ]] && grep -qxF "$name" "$manifest"
}

# True when this repo installed the skill under the current or a pre-rename manifest.
managed_here() {
    local dest="$1" name="$2"
    local manifest_name
    for manifest_name in "$MANIFEST_NAME" "${LEGACY_MANIFEST_NAMES[@]}"; do
        if manifest_has "$dest/$manifest_name" "$name"; then
            return 0
        fi
    done
    return 1
}

# True when an existing skill dir is an unmodified copy from this repo.
is_managed_copy() {
    local skill="$1" dest_skill="$2"
    [[ -f "$dest_skill/SKILL.md" ]] && cmp -s "$skill/SKILL.md" "$dest_skill/SKILL.md"
}

# Remove this repo's skill names from a dest (keeps unrelated user skills).
prune_our_skills() {
    local dest="$1"
    [[ -d "$dest" ]] || return 0
    assert_not_source_tree "$dest"
    local manifest="$dest/$MANIFEST_NAME"
    local legacy_name
    local skill name dest_skill
    for skill in "$SKILLS_DIR"/*; do
        [[ -d "$skill" ]] || continue
        name="$(basename "$skill")"
        dest_skill="$dest/$name"
        [[ -e "$dest_skill" || -L "$dest_skill" ]] || continue
        if managed_here "$dest" "$name" || is_managed_copy "$skill" "$dest_skill" || $FORCE; then
            if $DRY_RUN; then
                log "  prune $dest_skill"
            else
                rm -rf -- "$dest_skill"
            fi
        else
            log "  skip unmanaged $dest_skill (not installed by this repo; use --force)"
        fi
    done
    if ! $DRY_RUN; then
        local tmp="$manifest.tmp.$$"
        : > "$tmp"
        local source_manifest
        local manifests=("$manifest")
        for legacy_name in "${LEGACY_MANIFEST_NAMES[@]}"; do
            manifests+=("$dest/$legacy_name")
        done
        for source_manifest in "${manifests[@]}"; do
            [[ -f "$source_manifest" ]] || continue
            while IFS= read -r name; do
                [[ -e "$dest/$name" || -L "$dest/$name" ]] && printf '%s\n' "$name" >> "$tmp"
            done < "$source_manifest"
        done
        sort -u "$tmp" -o "$tmp"
        mv -f "$tmp" "$manifest"
        for legacy_name in "${LEGACY_MANIFEST_NAMES[@]}"; do
            rm -f -- "$dest/$legacy_name"
        done
    fi
}

# Overwrite only skill folders shipped by this repo. Other skills stay.
sync_skills() {
    local dest="$1"
    assert_not_source_tree "$dest"
    if ! $DRY_RUN; then
        mkdir -p "$dest"
    fi
    local manifest="$dest/$MANIFEST_NAME"
    local legacy_name
    local manifest_tmp="$dest/$MANIFEST_NAME.tmp.$$"
    if ! $DRY_RUN; then
        : > "$manifest_tmp"
    fi

    # Prune any previously managed skill that no longer exists in this repo (e.g. renamed aw-first)
    local old_manifest old_name
    local all_manifests=("$manifest")
    for legacy_name in "${LEGACY_MANIFEST_NAMES[@]}"; do
        all_manifests+=("$dest/$legacy_name")
    done
    for old_manifest in "${all_manifests[@]}"; do
        [[ -f "$old_manifest" ]] || continue
        while IFS= read -r old_name; do
            [[ -n "$old_name" ]] || continue
            if [[ ! -d "$SKILLS_DIR/$old_name" ]]; then
                if [[ -e "$dest/$old_name" || -L "$dest/$old_name" ]]; then
                    if $DRY_RUN; then
                        log "  prune removed skill $old_name from $dest"
                    else
                        rm -rf -- "$dest/$old_name"
                    fi
                fi
            fi
        done < "$old_manifest"
    done

    # Explicitly remove legacy renamed skills
    for legacy_skill in "aw-first"; do
        if [[ -e "$dest/$legacy_skill" || -L "$dest/$legacy_skill" ]]; then
            if $DRY_RUN; then
                log "  prune legacy renamed skill $legacy_skill from $dest"
            else
                rm -rf -- "$dest/$legacy_skill"
            fi
        fi
    done

    local skill name dest_skill stage
    for skill in "$SKILLS_DIR"/*; do
        [[ -d "$skill" ]] || continue
        name="$(basename "$skill")"
        dest_skill="$dest/$name"

        if should_skip_skill "$name"; then
            if [[ -e "$dest_skill" || -L "$dest_skill" ]]; then
                if managed_here "$dest" "$name" || is_managed_copy "$skill" "$dest_skill" || $FORCE; then
                    if $DRY_RUN; then
                        log "  prune skipped optional skill $name from $dest"
                    else
                        rm -rf -- "$dest_skill"
                    fi
                fi
            fi
            continue
        fi

        if [[ -e "$dest_skill" || -L "$dest_skill" ]]; then
            if ! managed_here "$dest" "$name" && ! is_managed_copy "$skill" "$dest_skill" && ! $FORCE; then
                log "  skip unmanaged $dest_skill (not installed by this repo; use --force)"
                continue
            fi
        fi

        if $DRY_RUN; then
            log "  skill $name -> $dest_skill"
            continue
        fi

        stage="$dest/.$name.tmp.$$"
        rm -rf -- "$stage"
        if [[ "$MODE" == "link" ]]; then
            ln -s "$skill" "$stage" || { rm -rf -- "$stage"; exit 1; }
        else
            cp -R "$skill" "$stage" || { rm -rf -- "$stage"; exit 1; }
        fi
        rm -rf -- "$dest_skill"
        mv "$stage" "$dest_skill"
        printf '%s\n' "$name" >> "$manifest_tmp"
    done
    if ! $DRY_RUN; then
        sort -u "$manifest_tmp" -o "$manifest_tmp"
        mv -f "$manifest_tmp" "$manifest"
        for legacy_name in "${LEGACY_MANIFEST_NAMES[@]}"; do
            rm -f -- "$dest/$legacy_name"
        done
    fi
}

install_rules_file() {
    local dest="$1"
    local src="$2"
    shift 2
    if $DRY_RUN; then
        log "  file -> $dest"
        return 0
    fi
    mkdir -p "$(dirname "$dest")"
    local target
    target="$(resolve_path "$dest")"
    local custom=""
    if [[ -f "$target" ]]; then
        local seen_src
        seen_src="$(mktemp "${target}.seen.XXXXXX")"
        cat "$src" > "$seen_src"
        printf '\n' >> "$seen_src"
        local h
        for h in "$@"; do
            printf '%s\n' "$h" >> "$seen_src"
        done
        custom="$(awk 'NR==FNR { if ($0 ~ /^## /) seen[$0]=1; next } /^## / { keep = !($0 in seen) } keep' "$seen_src" "$target")"
        rm -f "$seen_src"
    fi
    local tmp
    tmp="$(mktemp "${target}.tmp.XXXXXX")"
    if ! cat "$src" > "$tmp"; then
        rm -f "$tmp"
        return 1
    fi
    if [[ -n "$custom" ]]; then
        printf '\n%s\n' "$custom" >> "$tmp"
    fi
    if [[ -f "$target" ]] && cmp -s "$target" "$tmp"; then
        rm -f "$tmp"
        return 0
    fi
    if [[ -f "$target" ]]; then
        local backup="$target.bak.$(date +%Y%m%d%H%M%S).$$"
        cp -p "$target" "$backup"
        log "    backup -> $backup"
    fi
    chmod 644 "$tmp"
    mv -f "$tmp" "$target"
}

# Write the kernel to each editor's project rule path. Cursor needs MDC frontmatter.
install_editor_rules() {
    local root="$1"
    shift
    local editor dest src tmp_src=""
    for editor in "$@"; do
        src="$RULES_FILE"
        case "$editor" in
            cursor)
                dest="$root/.cursor/rules/precept.mdc"
                tmp_src="$(mktemp)"
                {
                    printf -- '---\ndescription: Precept engineering rules\nalwaysApply: true\n---\n\n'
                    cat "$RULES_FILE"
                } > "$tmp_src"
                src="$tmp_src"
                ;;
            cline)   dest="$root/.clinerules/precept.md" ;;
            copilot) dest="$root/.github/copilot-instructions.md" ;;
            kiro)    dest="$root/.kiro/steering/precept.md" ;;
        esac
        log "==> [editor:$editor] $dest"
        install_rules_file "$dest" "$src"
        INSTALLED+=("$editor|$dest|-")
        if [[ -n "$tmp_src" ]]; then
            rm -f "$tmp_src"
            tmp_src=""
        fi
    done
}

write_opencode_rules() {
    local rules_path="$HOME/.config/opencode/AGENTS.md"
    local config_file="$HOME/.config/opencode/opencode.json"
    if $DRY_RUN; then
        log "  file -> $rules_path"
        [[ -f "$config_file" ]] && log "  config -> $config_file"
        return 0
    fi
    local oc_has_engram=0
    local oc_is_compact=0
    if [[ -f "$config_file" ]]; then
        local oc_flags
        if ! oc_flags="$(python3 - "$config_file" "$rules_path" <<'PY'
import json, pathlib, sys
config_path = pathlib.Path(sys.argv[1])
rule_str = sys.argv[2]
try:
    data = json.loads(config_path.read_text(encoding="utf-8"))
except Exception as error:
    sys.exit(f"{config_path}: invalid JSON ({error})")
instructions = data.get("instructions", [])
if not isinstance(instructions, list):
    sys.exit(f"{config_path}: 'instructions' must be a list")
cleaned = [
    item for item in instructions
    if not (isinstance(item, str) and item.endswith("/opencode/AGENTS.md"))
]
if rule_str not in cleaned:
    cleaned.append(rule_str)
data["instructions"] = cleaned
backup = config_path.with_name(config_path.name + ".bak")
if not backup.exists():
    backup.write_bytes(config_path.read_bytes())
tmp = config_path.with_name(config_path.name + ".tmp")
tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
tmp.replace(config_path)

mcp = data.get("mcp")
engram_cfg = mcp.get("engram") if isinstance(mcp, dict) else None
has_engram = isinstance(engram_cfg, dict) and engram_cfg.get("enabled", True) is not False
cmd = engram_cfg.get("command") if isinstance(engram_cfg, dict) else None
is_compact = isinstance(cmd, list) and "--compact" in cmd
print(f"{int(has_engram)} {int(is_compact)}")
PY
)"
        then
            log "ERROR: cannot update $config_file; fix it manually and rerun."
            exit 1
        fi
        read -r oc_has_engram oc_is_compact <<< "$oc_flags"
    fi
    local staged_rules
    staged_rules="$(mktemp "${TMPDIR:-/tmp}/precept-opencode-rules.XXXXXX")"
    cat "$RULES_FILE" > "$staged_rules"
    if $WITH_ENGRAM && [[ "$oc_has_engram" == "1" ]]; then
        cat >> "$staged_rules" <<'EOF'

## OpenCode MCP Tool Mapping
- OpenCode registers `engram` MCP tools with prefix `engram_<tool>` (`engram_build`, `engram_mem_query`, `engram_search`, `engram_callers`, `engram_context`, `engram_impact`, `engram_symbols`, `engram_reuse`, `engram_mem_write`). Follow §3 **Code Navigation Invariant** with these tool names.
EOF
        if [[ "$oc_is_compact" == "1" ]]; then
            cat >> "$staged_rules" <<'EOF'
- This host runs `eg mcp --compact`: `callees`, `imports`, and `mem get` are absent from MCP—call CLI `eg callees`, `eg imports`, and `eg mem get` directly; never downgrade to `grep`.
EOF
        fi
    fi
    install_rules_file "$rules_path" "$staged_rules" \
        "## 0. engram Code Index - MANDATORY FIRST STEP" \
        "## OpenCode MCP Tool Mapping"
    rm -f "$staged_rules"
}

skill_count() {
    local n=0
    local d name
    for d in "$SKILLS_DIR"/*; do
        [[ -d "$d" ]] || continue
        name="$(basename "$d")"
        if should_skip_skill "$name"; then
            continue
        fi
        n=$((n + 1))
    done
    printf '%s' "$n"
}

# --- args ---
while [[ $# -gt 0 ]]; do
    case "$1" in
        --project) SCOPE="project"; shift ;;
        --user)    SCOPE="user"; shift ;;
        --host)
            if [[ $# -lt 2 || -z "$2" || "$2" == -* ]]; then
                log "ERROR: --host requires a comma-separated host list."
                usage
                exit 2
            fi
            HOSTS_FILTER="$2"
            HOSTS_FILTER_SET=true
            shift 2
            ;;
        --host=*)
            HOSTS_FILTER="${1#--host=}"
            if [[ -z "$HOSTS_FILTER" ]]; then
                log "ERROR: --host requires a comma-separated host list."
                usage
                exit 2
            fi
            HOSTS_FILTER_SET=true
            shift
            ;;
        --editors)
            if [[ $# -lt 2 || -z "$2" || "$2" == -* ]]; then
                log "ERROR: --editors requires a comma-separated editor list."
                usage
                exit 2
            fi
            EDITORS_FILTER="$2"
            shift 2
            ;;
        --editors=*)
            EDITORS_FILTER="${1#--editors=}"
            if [[ -z "$EDITORS_FILTER" ]]; then
                log "ERROR: --editors requires a comma-separated editor list."
                usage
                exit 2
            fi
            shift
            ;;
        --with-rust) WITH_RUST=true; shift ;;
        --without-rust) WITH_RUST=false; shift ;;
        --with-flutter) WITH_FLUTTER=true; shift ;;
        --without-flutter) WITH_FLUTTER=false; shift ;;
        --with-engram|--with-aw|--with-eg) WITH_ENGRAM=true; shift ;;
        --without-engram|--without-aw|--without-eg) WITH_ENGRAM=false; shift ;;
        --all)     WITH_RUST=true; WITH_FLUTTER=true; shift ;;
        --link)    MODE="link"; shift ;;
        --mirror-native) MIRROR_NATIVE=true; shift ;;
        --check-tools)   CHECK_TOOLS=true; shift ;;
        --install-tools) INSTALL_TOOLS=true; shift ;;
        --force)   FORCE=true; shift ;;
        --dry-run) DRY_RUN=true; shift ;;
        -h|--help) usage; exit 0 ;;
        *)
            log "Unknown option: $1"
            usage
            exit 1
            ;;
    esac
done

HOSTS_FILTER="$(printf '%s' "$HOSTS_FILTER" | tr 'A-Z' 'a-z' | tr -d ' ')"
if $HOSTS_FILTER_SET; then
    IFS=',' read -r -a _requested_hosts <<< "$HOSTS_FILTER"
    for _host in "${_requested_hosts[@]}"; do
        if [[ -z "$_host" ]]; then
            log "ERROR: --host contains an empty value."
            exit 2
        fi
        if [[ " ${SUPPORTED_HOSTS[*]} " != *" $_host "* ]]; then
            log "ERROR: unknown --host value: $_host"
            exit 2
        fi
    done
fi

EDITORS_FILTER="$(printf '%s' "$EDITORS_FILTER" | tr 'A-Z' 'a-z' | tr -d ' ')"
if [[ -n "$EDITORS_FILTER" ]]; then
    if [[ "$SCOPE" != "project" ]]; then
        log "ERROR: --editors requires --project."
        exit 2
    fi
    IFS=',' read -r -a _requested_editors <<< "$EDITORS_FILTER"
    for _editor in "${_requested_editors[@]}"; do
        if [[ " ${SUPPORTED_EDITORS[*]} " != *" $_editor "* ]]; then
            log "ERROR: unknown --editors value: '$_editor' (supported: ${SUPPORTED_EDITORS[*]})"
            exit 2
        fi
    done
fi

if [[ ! -f "$RULES_FILE" ]]; then
    log "Missing $RULES_FILE"
    exit 1
fi
if [[ ! -d "$SKILLS_DIR" ]]; then
    log "Missing $SKILLS_DIR"
    exit 1
fi

N_SKILLS="$(skill_count)"

log "========================================================"
log "==> Precept Setup"
log "    repo:        $REPO_DIR"
log "    scope:       $SCOPE"
log "    mode:        $MODE"
log "    skills:      $N_SKILLS"
if $WITH_RUST; then
    log "    rust skills: enabled (rust-pro; default; pass --without-rust to skip)"
else
    log "    rust skills: skipped (pass --with-rust to enable)"
fi
if $WITH_FLUTTER; then
    log "    flutter skills: enabled (flutter-pro; default; pass --without-flutter to skip)"
else
    log "    flutter skills: skipped (pass --with-flutter to enable)"
fi
if $WITH_ENGRAM; then
    log "    engram skill: enabled (engram-first; default; pass --without-engram to skip)"
else
    log "    engram skill: skipped (pass --with-engram to enable)"
fi
$DRY_RUN && log "    dry-run:     yes"
log "========================================================"

INSTALLED=()

if [[ "$SCOPE" == "project" ]]; then
    PROJECT_SKILLS="$PWD/.agents/skills"
    PROJECT_AGENTS="$PWD/AGENTS.md"
    log "==> Project scope ($PWD)"
    log "    skills -> $PROJECT_SKILLS"
    log "    rules  -> $PROJECT_AGENTS"
    if ! $DRY_RUN; then
        mkdir -p "$PROJECT_SKILLS"
    fi
    sync_skills "$PROJECT_SKILLS"
    install_rules_file "$PROJECT_AGENTS" "$RULES_FILE"
    INSTALLED+=("project|$PROJECT_AGENTS|$PROJECT_SKILLS")
    if [[ -n "$EDITORS_FILTER" ]]; then
        install_editor_rules "$PWD" "${_requested_editors[@]}"
    fi
else
    # Portable skill root (~/.agents/skills) scanned by Grok, Codex, Zed, and OpenCode.
    if host_wanted portable; then
        DEST="$HOME/.agents/skills"
        log "==> [portable] ~/.agents/skills"
        sync_skills "$DEST"
        INSTALLED+=("portable|-|$DEST")
    fi

    if host_wanted antigravity; then
        log "==> [antigravity] IDE + CLI"
        install_rules_file "$HOME/.gemini/GEMINI.md" "$RULES_FILE"
        sync_skills "$HOME/.gemini/config/skills"
        sync_skills "$HOME/.gemini/antigravity-cli/skills"
        INSTALLED+=("antigravity|$HOME/.gemini/GEMINI.md|$HOME/.gemini/config/skills + ~/.gemini/antigravity-cli/skills")
    elif [[ -z "$HOSTS_FILTER" ]]; then
        log "==> [antigravity] skipped (no ~/.gemini, agy, or gemini; pass --force or --host antigravity)"
    fi

    if host_wanted claude; then
        log "==> [claude] ~/.claude/CLAUDE.md + native skills root"
        install_rules_file "$HOME/.claude/CLAUDE.md" "$RULES_FILE"
        sync_skills "$HOME/.claude/skills"
        INSTALLED+=("claude|$HOME/.claude/CLAUDE.md|$HOME/.claude/skills")
    elif [[ -z "$HOSTS_FILTER" ]]; then
        log "==> [claude] skipped (Claude Code not detected; pass --force or --host claude)"
    fi

    if host_wanted grok; then
        log "==> [grok] ~/.grok/AGENTS.md (skills via ~/.agents/skills)"
        install_rules_file "$HOME/.grok/AGENTS.md" "$RULES_FILE"
        if $MIRROR_NATIVE; then
            sync_skills "$HOME/.grok/skills"
            INSTALLED+=("grok|$HOME/.grok/AGENTS.md|$HOME/.grok/skills + ~/.agents/skills")
        else
            prune_our_skills "$HOME/.grok/skills"
            INSTALLED+=("grok|$HOME/.grok/AGENTS.md|~/.agents/skills")
        fi
    elif [[ -z "$HOSTS_FILTER" ]]; then
        log "==> [grok] skipped (Grok not detected)"
    fi

    if host_wanted opencode; then
        log "==> [opencode] ~/.config/opencode/AGENTS.md (skills via ~/.agents/skills)"
        write_opencode_rules
        INSTALLED+=("opencode|$HOME/.config/opencode/AGENTS.md|~/.agents/skills")
    elif [[ -z "$HOSTS_FILTER" ]]; then
        log "==> [opencode] skipped (OpenCode not detected)"
    fi

    if host_wanted codex; then
        log "==> [codex] ~/.codex/AGENTS.md (skills via ~/.agents/skills)"
        install_rules_file "$HOME/.codex/AGENTS.md" "$RULES_FILE"
        if $MIRROR_NATIVE; then
            sync_skills "$HOME/.codex/skills"
            INSTALLED+=("codex|$HOME/.codex/AGENTS.md|$HOME/.codex/skills + ~/.agents/skills")
        else
            prune_our_skills "$HOME/.codex/skills"
            INSTALLED+=("codex|$HOME/.codex/AGENTS.md|~/.agents/skills")
        fi
    elif [[ -z "$HOSTS_FILTER" ]]; then
        log "==> [codex] skipped (Codex not detected)"
    fi

    if host_wanted zed; then
        log "==> [zed] ~/.config/zed/AGENTS.md (skills via ~/.agents/skills)"
        install_rules_file "$HOME/.config/zed/AGENTS.md" "$RULES_FILE"
        INSTALLED+=("zed|$HOME/.config/zed/AGENTS.md|~/.agents/skills")
    elif [[ -z "$HOSTS_FILTER" ]]; then
        log "==> [zed] skipped (Zed not detected; pass --force or --host zed)"
    fi

    if host_wanted zcode; then
        log "==> [zcode] ~/.zcode/AGENTS.md + native skills root"
        install_rules_file "$HOME/.zcode/AGENTS.md" "$RULES_FILE"
        sync_skills "$HOME/.zcode/skills"
        INSTALLED+=("zcode|$HOME/.zcode/AGENTS.md|$HOME/.zcode/skills")
    elif [[ -z "$HOSTS_FILTER" ]]; then
        log "==> [zcode] skipped (ZCode not detected; pass --force or --host zcode)"
    fi
fi

log "========================================================"
if [[ ${#INSTALLED[@]} -eq 0 ]]; then
    log "Nothing installed. Use --force or --host antigravity,claude,grok,opencode,codex,zed,zcode,portable"
    exit 1
fi
log "Done. Restart each agent session so it re-scans skills."
log ""
log "Host         Rules                                      Skills"
for row in "${INSTALLED[@]}"; do
    IFS='|' read -r host rules skills <<<"$row"
    printf '  %-12s %-43s %s\n' "$host" "$rules" "$skills"
done
log "========================================================"
log "Verify:"
log "  Antigravity: ask which skills are available, or /skills
  Claude Code: ask which skills are available, or /skills"
log "  Codex:       ask which skills are available, /skills, or codex exec 'What skills are installed?'"
log "  Grok Build:  grok inspect"
log "  Zed:         ask which skills are available in the Agent Panel, or /skills"
log "  OpenCode:    opencode debug config"
log "  ZCode:       Settings → Skills, or ask which skills are available"
log "========================================================"

if $CHECK_TOOLS || $INSTALL_TOOLS; then
    TOOL_ARGS=()
    $WITH_RUST && TOOL_ARGS+=(--with-rust)
    $DRY_RUN && TOOL_ARGS+=(--dry-run)
    if $INSTALL_TOOLS; then
        "$REPO_DIR/scripts/install-tools.sh" --install ${TOOL_ARGS[@]+"${TOOL_ARGS[@]}"}
    else
        "$REPO_DIR/scripts/install-tools.sh" --check --soft ${TOOL_ARGS[@]+"${TOOL_ARGS[@]}"}
    fi
fi
