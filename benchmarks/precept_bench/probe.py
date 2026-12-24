"""Probe all models from `kaggle benchmarks tasks models` against Model Proxy."""

from __future__ import annotations

import argparse
import os
import subprocess

from dotenv import load_dotenv

from precept_bench.config import BENCH_DIR, OUT_DIR


def _infer_vendor(slug: str) -> str:
    low = slug.lower()
    if low.startswith(("gemini", "gemma")):
        return "google"
    if low.startswith("claude"):
        return "anthropic"
    if low.startswith("gpt"):
        return "openai"
    if low.startswith("grok"):
        return "xai"
    return "unknown"


def _candidate_ids(slug: str) -> list[str]:
    vendor = _infer_vendor(slug)
    cands = [f"{vendor}/{slug}", f"{vendor}/{slug}@default"]
    if slug.endswith("-default"):
        base = slug[: -len("-default")]
        cands.append(f"{vendor}/{base}@default")
    return list(dict.fromkeys(cands))


def _list_cli_slugs() -> list[str]:
    proc = subprocess.run(
        ["kaggle", "benchmarks", "tasks", "models"],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    slugs: list[str] = []
    for line in proc.stdout.splitlines():
        s = line.strip()
        if not s or s.startswith(("Slug", "---", "usage:", "options:", "-h")):
            continue
        parts = s.split()
        if parts:
            slugs.append(parts[0])
    return slugs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send one short paid prompt to every Model Proxy model.")
    parser.add_argument("--execute", action="store_true", help="make the calls; without it nothing is sent")
    if not parser.parse_args(argv).execute:
        print("Dry run: pass --execute to call every listed model.")
        return 0
    load_dotenv(BENCH_DIR / ".env")
    os.environ.setdefault("LLM_DEFAULT", "google/gemini-3-flash-preview")
    os.environ.setdefault("LLM_DEFAULT_EVAL", "google/gemini-3-flash-preview")

    import kaggle_benchmarks as kb

    slugs = _list_cli_slugs()
    working: list[dict[str, str | int]] = []
    failed: list[tuple[str, str]] = []

    for slug in slugs:
        found = False
        last_err = ""
        for cand in _candidate_ids(slug):
            try:
                llm = kb.kaggle.load_model(cand)
                with kb.chats.new("probe") as chat:
                    llm.prompt(
                        "Reply with OK",
                        seed=0,
                        temperature=0,
                        reasoning=None,
                        extra_api_params={"max_tokens": 5},
                    )
                usage = chat.usage
                cost_nano = int(usage.total_cost_nanodollars or 0) if usage else 0
                lat_ms = int(usage.total_backend_latency_ms or 0) if usage else 0
                working.append({"cli_slug": slug, "proxy_id": cand, "cost_nano": cost_nano, "latency_ms": lat_ms})
                found = True
                break
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {str(exc)[:100]}"
        if not found:
            failed.append((slug, last_err))

    out_path = OUT_DIR / "model_availability.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Model Proxy Availability Probe",
        "",
        f"Working: {len(working)} / {len(slugs)}",
        "",
        "| CLI Slug | Proxy Model ID | Cost (nanodollars) | Latency (ms) |",
        "| :--- | :--- | ---: | ---: |",
    ]
    for row in working:
        lines.append(
            f"| `{row['cli_slug']}` | `{row['proxy_id']}` | {row['cost_nano']} | {row['latency_ms']} |"
        )
    if failed:
        lines.extend(["", "## Unavailable", "| CLI Slug | Last Error |", "| :--- | :--- |"])
        for slug, err in failed:
            lines.append(f"| `{slug}` | {err} |")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(working)} working, {len(failed)} unavailable)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
