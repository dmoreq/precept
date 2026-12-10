#!/usr/bin/env bash
# Check or install high-value CLI tools used by Precept rules and skills.
set -euo pipefail

MODE="check"
SOFT=false
WITH_RUST=false
DRY_RUN=false

# Format: "binary_name:brew_formula"
CORE_TOOLS=(
    "rg:ripgrep"
    "fd:fd"
    "sg:ast-grep"
    "jq:jq"
    "yq:yq"
    "bat:bat"
    "delta:git-delta"
    "gh:gh"
    "tokei:tokei"
    "shellcheck:shellcheck"
    "gitleaks:gitleaks"
    "duckdb:duckdb"
    "hyperfine:hyperfine"
)

RUST_TOOLS=(
    "cargo-nextest:cargo-nextest"
)

usage() {
    cat <<'EOF'
Usage: ./scripts/install-tools.sh [options]

Check or install high-value CLI tools referenced by Precept rules and skills.

Options:
  --check        Report installed/missing status for each tool (default)
  --install      Install missing tools via Homebrew (macOS/Linuxbrew)
  --soft         With --check, always exit 0 even if tools are missing
  --with-rust    Include optional Rust tools (cargo-nextest)
  --dry-run      Print install commands without executing them
  -h, --help     Show this help
EOF
}

log() { printf '%s\n' "$*"; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --check)     MODE="check"; shift ;;
        --install)   MODE="install"; shift ;;
        --soft)      SOFT=true; shift ;;
        --with-rust) WITH_RUST=true; shift ;;
        --dry-run)   DRY_RUN=true; shift ;;
        -h|--help)   usage; exit 0 ;;
        *)
            log "Unknown option: $1"
            usage
            exit 2
            ;;
    esac
done

TOOLS=("${CORE_TOOLS[@]}")
if $WITH_RUST; then
    TOOLS+=("${RUST_TOOLS[@]}")
fi

MISSING_FORMULAE=()

log "==> Precept CLI Tool Check"
printf '  %-15s %-10s %s\n' "TOOL" "STATUS" "LOCATION / PACKAGE"
for entry in "${TOOLS[@]}"; do
    cmd="${entry%%:*}"
    formula="${entry#*:}"
    if path="$(command -v "$cmd" 2>/dev/null)"; then
        printf '  %-15s %-10s %s\n' "$cmd" "installed" "$path"
    else
        printf '  %-15s %-10s %s\n' "$cmd" "missing" "$formula"
        MISSING_FORMULAE+=("$formula")
    fi
done

if [[ ${#MISSING_FORMULAE[@]} -eq 0 ]]; then
    log "All requested CLI tools are installed."
    exit 0
fi

if [[ "$MODE" == "check" ]]; then
    log "Missing ${#MISSING_FORMULAE[@]} tool(s). Run './scripts/install-tools.sh --install' (or './setup.sh --install-tools') to install."
    if $SOFT || $DRY_RUN; then
        exit 0
    fi
    exit 1
fi

if $DRY_RUN; then
    log "Dry-run: brew install ${MISSING_FORMULAE[*]}"
    exit 0
fi

if ! command -v brew >/dev/null 2>&1; then
    log "ERROR: Homebrew ('brew') is not available on PATH."
    log "Install missing packages manually with your OS package manager:"
    printf '  %s\n' "${MISSING_FORMULAE[*]}"
    exit 1
fi

log "==> Installing missing tools via Homebrew: ${MISSING_FORMULAE[*]}"
brew install "${MISSING_FORMULAE[@]}"
log "==> Done."
