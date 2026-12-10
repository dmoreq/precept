#!/usr/bin/env bash
# Reclaim expired untracked agent backup files (default: older than 24 hours).
# Usage: ./scripts/clean-backups.sh [--days N] [--yes] [ROOT...]
#   default   dry run, roots = .
#   --yes     delete matched untracked backups
#
# Narrow scope:
#   - *.bak.<8+ digits> under ROOT
#   - plain *.bak only under $HOME/.config, $HOME/.local, or */.tmp/*
#   - skips git-tracked files and protected trees (.git, node_modules, .venv, etc.)
set -euo pipefail

DAYS=1
APPLY=0
ROOTS=()

usage() {
    cat <<'EOF'
Usage: ./scripts/clean-backups.sh [--days N] [--yes] [ROOT...]

Reclaim expired untracked agent backup files (dry-run by default).

Options:
  --days N    Minimum age in days (positive integer, default: 1)
  --yes, -y   Delete matched files instead of dry-run
  -h, --help  Show this help
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --days)
            if [[ $# -lt 2 || -z "$2" ]]; then
                echo "clean-backups: --days requires a positive integer" >&2
                exit 2
            fi
            DAYS="$2"
            shift 2
            ;;
        --yes|-y)
            APPLY=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            ROOTS+=("$1")
            shift
            ;;
    esac
done

case "$DAYS" in
    ''|0|*[!0-9]*)
        echo "clean-backups: --days must be a positive integer" >&2
        exit 2
        ;;
esac

if [[ ${#ROOTS[@]} -eq 0 ]]; then
    ROOTS=(".")
fi

MINUTES=$((DAYS * 1440))
count=0
bytes=0

file_size() {
    local f="$1"
    local s
    s="$(wc -c < "$f" 2>/dev/null | tr -d '[:space:]')" || s=0
    case "$s" in
        ''|*[!0-9]*) printf '0' ;;
        *) printf '%s' "$s" ;;
    esac
}

in_scope() {
    local f="$1"
    local base
    base="$(basename "$f")"
    if [[ "$base" =~ \.bak\.[0-9]{8} ]]; then
        return 0
    fi
    if [[ "$base" == *.bak ]]; then
        case "$f" in
            "$HOME/.config/"*|"$HOME/.local/"*|*/.tmp/*|.tmp/*)
                return 0
                ;;
        esac
    fi
    return 1
}

while IFS= read -r -d '' f; do
    in_scope "$f" || continue
    dir="$(dirname "$f")"
    base="$(basename "$f")"
    if git -C "$dir" rev-parse --git-dir >/dev/null 2>&1 \
        && git -C "$dir" ls-files --error-unmatch -- "$base" >/dev/null 2>&1; then
        continue
    fi
    size="$(file_size "$f")"
    if [[ "$APPLY" -eq 1 ]]; then
        if rm -f -- "$f"; then
            printf 'deleted %10s  %s\n' "$size" "$f"
            count=$((count + 1))
            bytes=$((bytes + size))
        fi
    else
        printf '%10s  %s\n' "$size" "$f"
        count=$((count + 1))
        bytes=$((bytes + size))
    fi
done < <(find "${ROOTS[@]}" \
    -type d \( -name .git -o -name node_modules -o -name .venv \
        -o -name vendor -o -name target -o -name dist -o -name Library \
        -o -name anaconda3 -o -name miniconda3 -o -name site-packages \
        -o -name Homebrew -o -name Cellar -o -name .cache -o -name .cargo \
        -o -name .rustup -o -name .npm -o -name .bun -o -name go \) -prune \
    -o -type f \( -name '*.bak' -o -name '*.bak.*' \) -mmin +"$MINUTES" -print0 2>/dev/null || true)

if [[ "$APPLY" -eq 1 ]]; then
    printf 'deleted %d backup(s), %d bytes freed\n' "$count" "$bytes"
else
    printf 'dry run: %d backup(s), %d bytes would be freed (add --yes to delete)\n' "$count" "$bytes"
fi
