"""Skill study: does an agent open the right `SKILL.md`, follow it, and do better work?

CLI: python -m precept_bench.agentic.skill_eval {trigger,utility,report,compare,chart}. Runs are dry unless
--execute. Spend is capped across every invocation by `budget.jsonl`.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import re
import shutil
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from precept_bench.agentic import AGENTIC_DIR
from precept_bench.agentic.kaggle_runner import MAX_TOOL_ROUNDS, SKILLS_SUBDIR, run_case, skills_section
from precept_bench.agentic.prep import install_skills
from precept_bench.agentic.runner import execute_run
from precept_bench.agentic.skill_tasks import (
    ARMS,
    CHECKS,
    TASKS_DIR,
    compliance,
    load_tasks,
    prep_task,
    score_run,
)
from precept_bench.config import AGENTS_MD, CASES_DIR, SKILLS_DIR, load_models_config
from precept_bench.prompts import BARE_SYSTEM_PROMPT, build_user_prompt
from precept_bench.stats import cluster_bootstrap_ci, paired_signflip_pvalue, wilson_ci

EVAL_DIR = AGENTIC_DIR / "skill_eval"
CODEX_RUN_CAP = 250
KAGGLE_USD_CAP = 6.76  # $5.76 spent by the pilot plus $1.00 approved for the rules follow-up
CODEX_TIMEOUT_S = 300
UTILITY_TIMEOUT_S = 900
MASK_THRESHOLD = 2 / 3
WORKERS = 4
NO_SKILL = "none"


class BudgetReached(RuntimeError):
    """Raised before a call that could pass the approved Codex or Kaggle limit."""


@dataclass
class Budget:
    """Cumulative Codex-run and Kaggle-USD limits, shared by every process through one locked log.

    The Kaggle limit is only as strict as the amount held per call: a call that costs more than its
    hold can end above the limit by the difference.
    """

    path: Path
    codex_cap: int = CODEX_RUN_CAP
    kaggle_cap: float = KAGGLE_USD_CAP
    codex_runs: int = 0
    kaggle_usd: float = 0.0
    held_usd: float = 0.0

    def __post_init__(self) -> None:
        with self._locked():
            pass

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """Hold the file lock and refresh the totals from the log."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.with_suffix(".lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            lines = self.path.read_text(encoding="utf-8").splitlines() if self.path.exists() else []
            rows = [json.loads(line) for line in lines]
            self.codex_runs = sum(int(row.get("codex_runs", 0)) for row in rows)
            self.kaggle_usd = sum(float(row.get("kaggle_usd", 0.0)) for row in rows)
            self.held_usd = sum(float(row.get("held_usd", 0.0)) for row in rows)
            yield

    def _append(self, row: dict[str, Any]) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")

    def start_codex(self, note: str) -> None:
        """Count a Codex run before it starts, so that a crashed run still counts."""
        with self._locked():
            if self.codex_runs + 1 > self.codex_cap:
                raise BudgetReached(f"Codex limit reached: {self.codex_runs}/{self.codex_cap} runs")
            self.codex_runs += 1
            self._append({"codex_runs": 1, "note": note})

    def hold_kaggle(self, usd: float) -> None:
        """Reserve an amount for a call that is about to start; a crashed call keeps its hold."""
        with self._locked():
            if self.kaggle_usd + self.held_usd + usd > self.kaggle_cap:
                raise BudgetReached(f"Kaggle limit reached: ${self.kaggle_usd:.2f} of ${self.kaggle_cap:.2f}")
            self._append({"held_usd": usd})

    def settle_kaggle(self, held: float, actual: float, note: str) -> None:
        with self._locked():
            self.kaggle_usd += actual
            self._append({"held_usd": -held, "kaggle_usd": actual, "note": note})


def load_trigger_cases(
    source: Path, skills: Sequence[str] = (), per_type: int | None = None, types: Sequence[str] = (),
    per_skill: int | None = None,
) -> list[dict[str, Any]]:
    """Load routing-style cases from a file or directory, keeping the first N per skill or per skill and type."""
    files = sorted(source.glob("*.yaml")) if source.is_dir() else [source]
    seen: Counter[tuple[str, ...]] = Counter()
    cases: list[dict[str, Any]] = []
    for file in files:
        for case in yaml.safe_load(file.read_text(encoding="utf-8"))["cases"]:
            if (skills and case["skill"] not in skills) or (types and case["type"] not in types):
                continue
            key = (case["skill"], case["type"])
            seen.update([key, (case["skill"],)])
            within_type = per_type is None or seen[key] <= per_type
            if within_type and (per_skill is None or seen[(case["skill"],)] <= per_skill):
                cases.append(case)
    return cases


def classify(expected: str, opened: Sequence[str]) -> str:
    """Outcome of one run: hit, wrong, missed, false_trigger, or correct_none."""
    if expected == NO_SKILL:
        return "false_trigger" if opened else "correct_none"
    if expected in opened:
        return "hit"
    return "wrong" if opened else "missed"


def _rate(k: int, n: int) -> dict[str, Any]:
    low, high = wilson_ci(k, n) if n else (0.0, 0.0)
    return {"k": k, "n": n, "rate": k / n if n else None, "ci95": [low, high]}


def trigger_metrics(records: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Recall, wrong-open, miss, and false-trigger rates, per-skill recall, and confusion pairs."""
    rows = [row for row in records if not row.get("error")]
    outcomes = Counter(classify(row["expected"], row["skills_opened"]) for row in rows)
    n_skill = sum(outcomes[name] for name in ("hit", "wrong", "missed"))
    n_none = outcomes["false_trigger"] + outcomes["correct_none"]
    first = sum(row["skills_opened"][:1] == [row["expected"]] for row in rows)
    by_skill: dict[str, list[int]] = {}
    confusion: Counter[tuple[str, str]] = Counter()
    for row in rows:
        expected = row["expected"]
        if expected == NO_SKILL:
            continue
        cell = by_skill.setdefault(expected, [0, 0])
        cell[1] += 1
        if expected in row["skills_opened"]:
            cell[0] += 1
        else:
            confusion.update((expected, other) for other in row["skills_opened"])
    return {
        "runs": len(rows),
        "recall": _rate(outcomes["hit"], n_skill),
        "first_open_correct": _rate(first, n_skill),
        "wrong": _rate(outcomes["wrong"], n_skill),
        "missed": _rate(outcomes["missed"], n_skill),
        "false_trigger": _rate(outcomes["false_trigger"], n_none),
        "per_skill": {name: _rate(*cell) for name, cell in sorted(by_skill.items())},
        "confusion": [[a, b, n] for (a, b), n in confusion.most_common()],
    }


def rules_text(parts: Sequence[str] = (), source: Path = AGENTS_MD) -> str:
    """The rules file, or its title plus only the numbered `## N.` sections named in `parts`."""
    text = source.read_text(encoding="utf-8")
    if not parts:
        return text
    title, *sections = re.split(r"(?m)^(?=## \d+\.)", text)
    by_number = {section[3:].split(".", 1)[0]: section for section in sections}
    if unknown := sorted(set(parts) - set(by_number)):
        raise ValueError(f"Unknown rules section(s): {', '.join(unknown)}")
    return title + "".join(section for number, section in by_number.items() if number in parts)


def _kaggle_call(slug: str, system: str, max_rounds: int) -> Callable[[dict[str, Any], Path], dict[str, Any]]:
    from precept_bench.auth import ensure_fresh_proxy_auth
    from precept_bench.run import _resolve_kbench_llm

    ensure_fresh_proxy_auth()
    llm = _resolve_kbench_llm(slug)
    import kaggle_benchmarks as kbench

    kbench.config.disable_console_mode()

    def call(case: dict[str, Any], workspace: Path) -> dict[str, Any]:
        prompt = f"{system}\n\n{skills_section(workspace / SKILLS_SUBDIR, case['case_id'])}"
        return run_case(llm, workspace, prompt, build_user_prompt(case), max_rounds)

    return call


def _codex_call(system: str) -> Callable[[dict[str, Any], Path], dict[str, Any]]:
    def call(case: dict[str, Any], run_dir: Path) -> dict[str, Any]:
        (run_dir / "SYSTEM.md").write_text(system, encoding="utf-8")
        (run_dir / "PROMPT.md").write_text(build_user_prompt(case), encoding="utf-8")
        return execute_run(run_dir, timeout=CODEX_TIMEOUT_S, runner="codex", sandbox="read-only")

    return call


def claim_label(root: Path, config: dict[str, Any]) -> None:
    """Bind an output folder to one setup, so that a resumed batch cannot mix models, rules, or skills."""
    path = root / "config.json"
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != config:
        raise ValueError(f"{root.name} was recorded with another setup; use a new --label")
    root.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=1), encoding="utf-8")


def _skills_digest(skills_dir: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(skills_dir.glob("*/SKILL.md")):
        digest.update(path.parent.name.encode() + path.read_bytes())
    return digest.hexdigest()


def run_trigger(
    host: str,
    label: str,
    cases: list[dict[str, Any]],
    call: Callable[[dict[str, Any], Path], dict[str, Any]],
    budget: Budget,
    *,
    runs: int = 1,
    skills_dir: Path = SKILLS_DIR,
    exclude: dict[str, Sequence[str]] | None = None,
    hold_usd: float = 0.0,
    out_root: Path = EVAL_DIR / "trigger",
    workers: int = WORKERS,
) -> list[dict[str, Any]]:
    """Run each case; `exclude` maps an expected skill to neighbours removed from its catalog."""
    exclude = exclude or {}
    root = out_root / label

    def one(item: tuple[dict[str, Any], int]) -> dict[str, Any] | None:
        case, run = item
        run_dir = root / case["case_id"] / f"r{run}"
        record_path = run_dir / "record.json"
        if record_path.exists():
            return json.loads(record_path.read_text(encoding="utf-8"))
        if run_dir.exists():
            shutil.rmtree(run_dir)
        run_dir.mkdir(parents=True)
        dropped = list(exclude.get(case["expected_skill"], ()))
        install_skills(run_dir, skills_dir, exclude=dropped)
        note = f"{label}/{case['case_id']}/r{run}"
        try:
            if host == "codex":
                budget.start_codex(note)
                result = call(case, run_dir)
                error = None if result["returncode"] == 0 else f"returncode {result['returncode']}"
            else:
                budget.hold_kaggle(hold_usd)
                spent = hold_usd
                try:
                    result = call(case, run_dir)
                    spent, error = result["cost_usd"], None
                except Exception as exc:  # one failed proxy call must not stop the batch
                    result, error = {"skills_opened": []}, f"{type(exc).__name__}: {str(exc)[:200]}"
                finally:
                    budget.settle_kaggle(hold_usd, spent, note)
        except BudgetReached as exc:
            print(exc, flush=True)
            return None
        finally:
            shutil.rmtree(run_dir / ".agents", ignore_errors=True)
            shutil.rmtree(run_dir / ".git", ignore_errors=True)
        record = {
            "label": label, "host": host, "case_id": case["case_id"], "skill": case["skill"],
            "type": case["type"], "expected": case["expected_skill"], "run": run,
            "excluded": dropped, "error": error, **result,
        }
        if error is None:
            record_path.write_text(json.dumps(record), encoding="utf-8")
        return record

    items = [(case, run) for run in range(1, runs + 1) for case in cases]
    records: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for done, record in enumerate(pool.map(one, items), 1):
            if record is not None:
                records.append(record)
            if done % 20 == 0 or done == len(items):
                failed = sum(1 for row in records if row["error"])
                print(
                    f"{label}: {done}/{len(items)} errors={failed} "
                    f"codex={budget.codex_runs} kaggle=${budget.kaggle_usd:.3f}", flush=True,
                )
    return records


def load_records(label: str, out_root: Path = EVAL_DIR / "trigger") -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out_root / label).glob("*/r*/record.json"))]


def format_metrics(label: str, result: dict[str, Any]) -> str:
    """Compact Markdown summary with counts, so that every rate can be recomputed."""
    def cell(entry: dict[str, Any]) -> str:
        if not entry["n"]:
            return "n/a"
        low, high = entry["ci95"]
        return f"{entry['rate']:.1%} ({entry['k']}/{entry['n']}, CI {low:.1%} to {high:.1%})"

    lines = [f"## {label} ({result['runs']} runs)"]
    lines += [f"- {key}: {cell(result[key])}" for key in
              ("recall", "first_open_correct", "wrong", "missed", "false_trigger")]
    weakest = sorted(result["per_skill"].items(), key=lambda kv: (kv[1]["rate"], kv[0]))
    lines.append("- per skill: " + ", ".join(f"{name} {v['k']}/{v['n']}" for name, v in weakest))
    lines.append("- confusion: " + ", ".join(f"{a} -> {b} x{n}" for a, b, n in result["confusion"][:15]))
    return "\n".join(lines)


def utility_schedule(task_ids: Sequence[str], runs: int, arms: Sequence[str] = ARMS) -> list[tuple[str, str, int]]:
    """`(task, arm, run)` with the arm order rotated per task and run, so that drift hits every arm."""
    plan: list[tuple[str, str, int]] = []
    for run in range(1, runs + 1):
        for index, task_id in enumerate(task_ids):
            offset = (run - 1 + index) % len(arms)
            plan += [(task_id, arm, run) for arm in (*arms[offset:], *arms[:offset])]
    return plan


def run_utility(plan: Sequence[tuple[str, str, int]], budget: Budget, skills_dir: Path, out_root: Path,
                workers: int = WORKERS) -> None:
    """Run, score, and check each planned Codex session; finished sessions are skipped."""
    tasks = load_tasks()

    def one(item: tuple[str, str, int]) -> None:
        task_id, arm, run = item
        task = tasks[task_id]
        run_dir = out_root / arm / task_id / f"r{run}"
        if (run_dir / "record.json").exists():
            return
        try:
            budget.start_codex(f"utility/{arm}/{task_id}/r{run}")
        except BudgetReached as exc:
            print(exc, flush=True)
            return
        prep_task(run_dir, task, arm, skills_dir)
        usage = execute_run(run_dir, timeout=UTILITY_TIMEOUT_S, runner="codex")
        shutil.rmtree(run_dir / ".agents", ignore_errors=True)
        shutil.rmtree(run_dir / ".git", ignore_errors=True)
        if usage["returncode"] != 0:  # no record, so that a rerun repeats the failed session
            print(f"{arm}/{task_id}/r{run}: rc={usage['returncode']}, not recorded", flush=True)
            return
        record = {
            "task": task_id, "skill": task["skill"], "arm": arm, "run": run, **usage,
            "contaminated": str(TASKS_DIR) in (run_dir / "out.jsonl").read_text(encoding="utf-8"),
            "result": score_run(run_dir, task), "checks": compliance(run_dir, task),
        }
        (run_dir / "record.json").write_text(json.dumps(record), encoding="utf-8")
        print(f"{arm}/{task_id}/r{run}: rc={usage['returncode']} {usage['duration_s']}s codex={budget.codex_runs}",
              flush=True)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, plan))


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def masked_checks(records: Sequence[dict[str, Any]]) -> dict[str, set[str]]:
    """Checks per skill that the `none` arm already passes in at least 2/3 of runs."""
    masked: dict[str, set[str]] = {}
    for skill, checks in CHECKS.items():
        base = [r["checks"] for r in records if r["arm"] == "none" and r["skill"] == skill]
        masked[skill] = {name for name, _, _ in checks if base and _mean([c[name] for c in base]) >= MASK_THRESHOLD}
    return masked


def utility_metrics(records: Sequence[dict[str, Any]], arms: Sequence[str] = ARMS) -> dict[str, Any]:
    """Mean score, cost, and duration per arm; paired differences; compliance on unmasked checks."""
    rows = [r for r in records if r["returncode"] == 0 and not r["contaminated"]]
    cells = {(r["task"], r["run"], r["arm"]): r for r in rows}
    masked = masked_checks(rows)
    kinds = {skill: {name: kind for name, kind, _ in checks} for skill, checks in CHECKS.items()}
    out: dict[str, Any] = {"runs": len(rows), "excluded": len(records) - len(rows), "arms": {}, "paired": {}, "by_task": {}}
    for arm in arms:
        group = [r for r in rows if r["arm"] == arm]
        if not group:
            continue
        kept: dict[str, list[bool]] = {"must": [], "avoid": []}
        for row in group:
            for name, passed in row["checks"].items():
                if name not in masked[row["skill"]]:
                    kept[kinds[row["skill"]][name]].append(passed)
        out["arms"][arm] = {
            "n": len(group), "score": _mean([r["result"]["score"] for r in group]),
            "cost": _mean([r["cost"] for r in group]), "duration_s": _mean([r["duration_s"] for r in group]),
            "opened_target": sum(r["skill"] in r["skills_opened"] for r in group),
            "compliance": {kind: [sum(v), len(v)] for kind, v in kept.items()},
        }
    for base, new in (("none", "forced"), ("placebo", "forced"), ("none", "self"), ("none", "placebo")):
        keys = sorted((t, r) for t, r, a in cells if a == base and (t, r, new) in cells)
        if keys:
            diffs = [cells[(*k, new)]["result"]["score"] - cells[(*k, base)]["result"]["score"] for k in keys]
            low, high = cluster_bootstrap_ci(diffs, [task for task, _ in keys])
            cost = [cells[(*k, new)]["cost"] / cells[(*k, base)]["cost"] for k in keys]
            out["paired"][f"{new}-{base}"] = {
                "pairs": len(keys), "score_diff": _mean(diffs), "ci95": [low, high], "cost_ratio": _mean(cost)}
    for task in sorted({r["task"] for r in rows}):
        out["by_task"][task] = {
            arm: _mean([r["result"]["score"] for r in rows if (r["task"], r["arm"]) == (task, arm)])
            for arm in arms if any((r["task"], r["arm"]) == (task, arm) for r in rows)}
    out["masked"] = {skill: sorted(names) for skill, names in masked.items()}
    out["checks"] = {
        skill: {name: {arm: [sum(v), len(v)] for arm in arms
                       if (v := [r["checks"][name] for r in rows if (r["skill"], r["arm"]) == (skill, arm)])}
                for name in kinds[skill]}
        for skill in CHECKS}
    return out


def _csv(value: str) -> list[str]:
    return [item for item in value.split(",") if item]


def _parse_exclude(raw: Sequence[str]) -> dict[str, list[str]]:
    """Parse repeated `skill=neighbour[,neighbour]` options."""
    pairs = (item.split("=", 1) for item in raw)
    return {skill: neighbours.split(",") for skill, neighbours in pairs}


def _cmd_trigger(args: argparse.Namespace) -> None:
    source = args.cases or CASES_DIR / "dev" / "routing"
    cases = load_trigger_cases(source, _csv(args.skills), args.per_type, _csv(args.types), args.per_skill)
    budget = Budget(EVAL_DIR / "budget.jsonl")
    print(f"{args.label}: {len(cases) * args.runs} runs on {args.host} (codex={budget.codex_runs}/{budget.codex_cap}, "
          f"kaggle=${budget.kaggle_usd:.3f}/${budget.kaggle_cap:g}). Pass --execute to run.")
    if not args.execute:
        return
    system = BARE_SYSTEM_PROMPT if args.no_rules else rules_text(_csv(args.rules_parts), args.rules_file)
    claim_label(EVAL_DIR / "trigger" / args.label, {
        "host": args.host, "model": load_models_config()[args.model].slug if args.host == "kaggle" else "codex default",
        "system_sha256": hashlib.sha256(system.encode()).hexdigest(), "skills_sha256": _skills_digest(args.skills_dir),
        "exclude": args.exclude, "max_rounds": args.max_rounds if args.host == "kaggle" else None,
    })
    call = _codex_call(system) if args.host == "codex" else _kaggle_call(
        load_models_config()[args.model].slug, system, args.max_rounds)
    records = run_trigger(
        args.host, args.label, cases, call, budget, runs=args.runs, skills_dir=args.skills_dir,
        exclude=_parse_exclude(args.exclude), hold_usd=args.hold_usd, workers=args.workers,
    )
    print(format_metrics(args.label, trigger_metrics(records)))


def _cmd_utility(args: argparse.Namespace) -> None:
    out_root = EVAL_DIR / args.label
    if not args.report:
        plan = utility_schedule(_csv(args.tasks) or list(load_tasks()), args.runs, _csv(args.arms) or ARMS)
        budget = Budget(EVAL_DIR / "budget.jsonl")
        print(f"{len(plan)} Codex runs (used {budget.codex_runs}/{budget.codex_cap}). Pass --execute to run.")
        if not args.execute:
            return
        run_utility(plan, budget, args.skills_dir, out_root, args.workers)
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out_root.glob("*/*/r*/record.json"))]
    print(json.dumps(utility_metrics(records), indent=1))


def _cmd_report(args: argparse.Namespace) -> None:
    for label in args.labels:
        print(format_metrics(label, trigger_metrics(load_records(label))))


CHART_ROWS = (
    ("nano, rules in prompt", ("nano-rules",), True),
    ("nano, no rules", ("nano-norules",), False),
    ("Sonnet 5, all skills", ("sonnet-rules",), False),
    ("Codex, 6 weakest skills", ("codex-weak-dev",), False),
    ("3 agents, old descriptions", tuple(f"{host}-fresh-baseline" for host in ("codex", "sonnet", "nano")), False),
    ("3 agents, 6 new descriptions", tuple(f"{host}-fresh-edited" for host in ("codex", "sonnet", "nano")), True),
)
CHART_ARMS = (("No skill", "none"), ("Unrelated skill in prompt", "placebo"),
              ("Agent picks a skill", "self"), ("Right skill in prompt", "forced"))


def paired_records(old: Iterable[dict[str, Any]], new: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], ...]:
    """Keep only the runs that both versions finished, so that a stopped batch cannot skew a comparison."""
    first, second = ({(r["case_id"], r["run"]): r for r in rows} for rows in (old, new))
    keys = sorted(first.keys() & second.keys())
    return [first[key] for key in keys], [second[key] for key in keys]


def compare_versions(pairs: Sequence[tuple[dict[str, Any], dict[str, Any]]]) -> dict[str, Any]:
    """Paired change in opening the expected skill, overall and per expected skill."""
    outcomes = [(old, classify(old["expected"], old["skills_opened"]), classify(new["expected"], new["skills_opened"]))
                for old, new in pairs]
    bad = ("wrong", "false_trigger")
    scored = [(row, before == "hit", after == "hit") for row, before, after in outcomes if row["expected"] != NO_SKILL]
    diffs = [float(after) - float(before) for _, before, after in scored]
    clusters = [row["case_id"] for row, _, _ in scored]
    prompts = set(clusters)
    by_prompt = [_mean([d for d, c in zip(diffs, clusters, strict=True) if c == name]) for name in prompts]
    per_skill: dict[str, list[int]] = {}
    for row, before, after in scored:
        cell = per_skill.setdefault(row["expected"], [0, 0, 0])
        for index, value in enumerate((before, after, True)):
            cell[index] += value
    return {
        "pairs": len(scored), "old": sum(b for _, b, _ in scored), "new": sum(a for _, _, a in scored),
        "wrong_or_false": [sum(o[1] in bad for o in outcomes), sum(o[2] in bad for o in outcomes)],
        "gains": diffs.count(1.0), "losses": diffs.count(-1.0), "p_signflip": paired_signflip_pvalue(diffs),
        "per_prompt_diff": _mean(by_prompt), "per_prompt_ci95": list(cluster_bootstrap_ci(diffs, clusters)),
        "per_skill_old_new_n": dict(sorted(per_skill.items())),
    }


def _cmd_compare(args: argparse.Namespace) -> None:
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for old, new in zip(_csv(args.old), _csv(args.new), strict=True):
        pairs += zip(*paired_records(load_records(old), load_records(new)), strict=True)
    print(json.dumps(compare_versions(pairs), indent=1))


def _cmd_chart(args: argparse.Namespace) -> None:
    from precept_bench.visualize import build_skill_study_svg

    rows = []
    for name, labels, highlighted in CHART_ROWS:
        records: list[dict[str, Any]] = []
        for label in labels:
            version = 1 if label.endswith("-edited") else 0
            stem = label.removesuffix("-edited").removesuffix("-baseline")
            records += paired_records(load_records(f"{stem}-baseline"), load_records(f"{stem}-edited"))[version] \
                if stem != label else load_records(label)
        if name.startswith("Sonnet"):  # the preregistered sample is the first positive prompt per skill
            chosen = {c["case_id"] for c in load_trigger_cases(CASES_DIR / "dev" / "routing", (), 1, ("positive",))}
            records = [r for r in records if r["case_id"] in chosen]
        rows.append((name, trigger_metrics(records)["recall"], highlighted))
    saved = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((EVAL_DIR / "utility").glob("*/*/r*/record.json"))]
    result = utility_metrics(saved)
    ratios = {"none": 1.0, **{arm: result["paired"][f"{arm}-none"]["cost_ratio"] for arm in ("placebo", "self", "forced")}}
    arms = [(name, result["arms"][arm]["score"], ratios[arm]) for name, arm in CHART_ARMS]
    args.svg.write_text(build_skill_study_svg(rows, arms, "PILOT"), encoding="utf-8")
    print(f"Wrote {args.svg}: " + ", ".join(f"{name} {rate['k']}/{rate['n']}" for name, rate, _ in rows))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="precept_bench.agentic.skill_eval", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    trig = sub.add_parser("trigger", help="run trigger cases (dry run unless --execute)")
    trig.add_argument("--host", choices=("kaggle", "codex"), required=True)
    trig.add_argument("--label", required=True, help="output folder name; finished cases are skipped")
    trig.add_argument("--model", default="fast", help="alias in models.yaml (kaggle host only)")
    trig.add_argument("--cases", type=Path, default=None, help="case file or folder (default: dev routing)")
    trig.add_argument("--skills", default="", help="comma-separated case owners to keep")
    trig.add_argument("--types", default="", help="comma-separated case types to keep")
    trig.add_argument("--per-type", type=int, default=None, help="first N cases per skill and case type")
    trig.add_argument("--per-skill", type=int, default=None, help="first N cases per skill")
    trig.add_argument("--runs", type=int, default=1)
    trig.add_argument("--skills-dir", type=Path, default=SKILLS_DIR)
    trig.add_argument("--exclude", action="append", default=[], help="skill=neighbour[,neighbour]; repeatable")
    trig.add_argument("--no-rules", action="store_true", help="omit rules/AGENTS.md from the system prompt")
    trig.add_argument("--rules-file", type=Path, default=AGENTS_MD, help="use another rules text")
    trig.add_argument("--rules-parts", default="", help="keep only these numbered rules sections, such as 1,5")
    trig.add_argument("--hold-usd", type=float, default=0.06, help="worst-case reservation per Kaggle run")
    trig.add_argument("--max-rounds", type=int, default=MAX_TOOL_ROUNDS, help="tool rounds per Kaggle run")
    trig.add_argument("--workers", type=int, default=WORKERS)
    trig.add_argument("--execute", action="store_true")
    trig.set_defaults(func=_cmd_trigger)
    util = sub.add_parser("utility", help="run the utility tasks on Codex (dry run unless --execute)")
    util.add_argument("--label", default="utility")
    util.add_argument("--tasks", default="")
    util.add_argument("--arms", default="")
    util.add_argument("--runs", type=int, default=3)
    util.add_argument("--skills-dir", type=Path, default=SKILLS_DIR)
    util.add_argument("--workers", type=int, default=WORKERS)
    util.add_argument("--execute", action="store_true")
    util.add_argument("--report", action="store_true", help="only recompute metrics from saved records")
    util.set_defaults(func=_cmd_utility)
    rep = sub.add_parser("report", help="recompute metrics from saved records")
    rep.add_argument("labels", nargs="+")
    rep.set_defaults(func=_cmd_report)
    comp = sub.add_parser("compare", help="paired comparison of two label lists from saved records")
    comp.add_argument("--old", required=True, help="comma-separated labels")
    comp.add_argument("--new", required=True, help="comma-separated labels, in the same order")
    comp.set_defaults(func=_cmd_compare)
    chart = sub.add_parser("chart", help="draw the study chart from saved records")
    chart.add_argument("--svg", type=Path, required=True)
    chart.set_defaults(func=_cmd_chart)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
