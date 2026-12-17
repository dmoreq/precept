"""Deterministic code graders and blinded binary rubric LLM judge wrapper."""

from __future__ import annotations

import ast
import concurrent.futures
import json
import re
import subprocess
import textwrap
import uuid
from pathlib import Path
from typing import Any

from precept_bench.config import WORK_DIR

_EMOJI_RE = re.compile(
    "["
    "\U0001f300-\U0001f5ff"
    "\U0001f600-\U0001f64f"
    "\U0001f680-\U0001f6ff"
    "\U0001f900-\U0001f9ff"
    "\U0001fa70-\U0001faff"
    "\u2600-\u26ff"
    "\u2700-\u27bf"
    "]"
)
_CODE_BLOCK_RE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL)
_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)


def _extract_json_object(text: str) -> dict[str, Any] | None:
    """Extract first valid JSON object from raw text or fenced code block."""
    candidates = [text.strip()]
    candidates.extend(m.group(1).strip() for m in _JSON_BLOCK_RE.finditer(text))
    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        candidates.append(brace_match.group(0))
    for raw in candidates:
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    return None


def _extract_python_code(text: str) -> str:
    """Extract Python code blocks if present, otherwise return raw text."""
    blocks = [m.group(1) for m in _CODE_BLOCK_RE.finditer(text)]
    return "\n\n".join(blocks) if blocks else text


def grade_check(
    response_text: str,
    check: dict[str, Any] | str,
    case: dict[str, Any] | None = None,
    work_dir: Path = WORK_DIR,
) -> dict[str, Any]:
    """Run a single deterministic check and return {name, passed, detail, construct}."""
    spec = {"type": check} if isinstance(check, str) else check
    ctype = str(spec["type"])
    construct = str(spec.get("construct", "quality"))
    case = case or {}

    if ctype == "json_skill_equals":
        expected = str(spec.get("expected", case.get("expected_skill", ""))).strip()
        obj = _extract_json_object(response_text)
        actual = str(obj.get("skill", "")).strip() if obj else None
        passed = actual == expected
        return {
            "name": ctype,
            "passed": passed,
            "detail": f"expected={expected!r}, got={actual!r}",
            "construct": construct,
        }

    if ctype == "tool_call_equals":
        expected_tool = str(spec.get("tool", case.get("expected_tool", ""))).strip()
        obj = _extract_json_object(response_text)
        if not obj:
            return {
                "name": ctype,
                "passed": False,
                "detail": "no valid JSON object found",
                "construct": construct,
            }
        actual_tool = str(obj.get("tool", "")).strip()
        if actual_tool != expected_tool:
            return {
                "name": ctype,
                "passed": False,
                "detail": f"expected tool={expected_tool!r}, got={actual_tool!r}",
                "construct": construct,
            }
        expected_args = spec.get("args_contains") or case.get("expected_args_contains") or {}
        actual_args = obj.get("args") if isinstance(obj.get("args"), dict) else {}
        for k, v in expected_args.items():
            if k not in actual_args or str(v) not in str(actual_args[k]):
                return {
                    "name": ctype,
                    "passed": False,
                    "detail": f"arg {k!r} expected to contain {v!r}, got {actual_args.get(k)!r}",
                    "construct": construct,
                }
        return {"name": ctype, "passed": True, "detail": f"tool={actual_tool!r}", "construct": construct}

    if ctype == "regex_present":
        pattern = str(spec["pattern"])
        flags = re.IGNORECASE if spec.get("ignore_case") else 0
        matched = bool(re.search(pattern, response_text, flags))
        return {
            "name": f"regex_present:{pattern}",
            "passed": matched,
            "detail": f"matched={matched}",
            "construct": construct,
        }

    if ctype == "regex_absent":
        pattern = str(spec["pattern"])
        flags = re.IGNORECASE if spec.get("ignore_case") else 0
        matched = bool(re.search(pattern, response_text, flags))
        return {
            "name": f"regex_absent:{pattern}",
            "passed": not matched,
            "detail": f"found={matched}",
            "construct": construct,
        }

    if ctype == "no_emoji":
        match = _EMOJI_RE.search(response_text)
        return {
            "name": ctype,
            "passed": match is None,
            "detail": "clean" if match is None else f"found emoji {match.group(0)!r}",
            "construct": construct,
        }

    if ctype == "max_lines":
        limit = int(spec["limit"])
        lines = len(response_text.strip().splitlines())
        return {
            "name": f"max_lines:{limit}",
            "passed": lines <= limit,
            "detail": f"lines={lines}/{limit}",
            "construct": construct,
        }

    if ctype == "python_parses":
        code = _extract_python_code(response_text)
        try:
            ast.parse(code)
            return {"name": ctype, "passed": True, "detail": "ast.parse ok", "construct": construct}
        except SyntaxError as exc:
            return {
                "name": ctype,
                "passed": False,
                "detail": f"SyntaxError: {exc.msg} (line {exc.lineno})",
                "construct": construct,
            }

    if ctype == "ruff_clean":
        code = _extract_python_code(response_text)
        work_dir.mkdir(parents=True, exist_ok=True)
        tmp_file = work_dir / f"check_{uuid.uuid4().hex[:8]}.py"
        try:
            tmp_file.write_text(code, encoding="utf-8")
            proc = subprocess.run(
                ["ruff", "check", "--no-cache", str(tmp_file)],
                capture_output=True,
                text=True,
                timeout=15,
            )
            passed = proc.returncode == 0
            detail = "ruff clean" if passed else (proc.stdout.strip() or proc.stderr.strip())
            return {"name": ctype, "passed": passed, "detail": detail[:300], "construct": construct}
        except FileNotFoundError:
            return {
                "name": ctype,
                "passed": True,
                "detail": "ruff not installed (skipped)",
                "construct": construct,
            }
        finally:
            tmp_file.unlink(missing_ok=True)

    raise ValueError(f"Unknown deterministic check type: {ctype}")


def run_deterministic_checks(
    response_text: str,
    checks: list[dict[str, Any] | str] | None,
    case: dict[str, Any] | None = None,
    work_dir: Path = WORK_DIR,
) -> list[dict[str, Any]]:
    """Execute all deterministic checks for a response."""
    if not checks:
        return []
    return [grade_check(response_text, chk, case=case, work_dir=work_dir) for chk in checks]


def make_blind_judge_prompt_fn(user_prompt: str):
    """Build a prompt_fn that passes only user task prompt, response, and criteria (no system prompt or arm)."""

    def _prompt_fn(criteria: Any, response_text: str) -> str:
        formatted = "\n".join(f"{i + 1}. {c}" for i, c in enumerate(criteria))
        return textwrap.dedent(
            f"""\
            You are an impartial and strict senior engineering evaluator.

            ### User Task
            {user_prompt}

            ### Candidate Response
            {response_text}

            ### Criteria
            {formatted}

            ### Protocol
            Evaluate each criterion independently (pass/fail). Be strict: if evidence is missing or ambiguous, fail."""
        )

    return _prompt_fn


def run_judge_checks(
    response_text: str,
    criteria: list[str] | None,
    judge_llm: Any,
    user_prompt: str = "",
    timeout_seconds: float = 60.0,
) -> list[dict[str, Any]]:
    """Run single-call blinded rubric assessment via kaggle_benchmarks with a hard timeout."""
    if not criteria:
        return []
    import kaggle_benchmarks as kbench

    def _call() -> Any:
        return kbench.assertions.assess_response_with_judge(
            criteria=criteria,
            response_text=response_text,
            judge_llm=judge_llm,
            prompt_fn=make_blind_judge_prompt_fn(user_prompt),
        )

    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = executor.submit(_call)
    try:
        report = future.result(timeout=timeout_seconds)
    except concurrent.futures.TimeoutError as exc:
        executor.shutdown(wait=False, cancel_futures=True)
        raise TimeoutError(f"Judge call timed out after {timeout_seconds}s") from exc
    finally:
        executor.shutdown(wait=False)
    if report is None or not getattr(report, "results", None):
        raise RuntimeError("Judge returned no results (API error or schema failure)")

    out: list[dict[str, Any]] = []
    for idx, res in enumerate(report.results):
        crit = criteria[idx] if idx < len(criteria) else getattr(res, "criterion", f"criterion_{idx}")
        out.append(
            {
                "criterion": crit,
                "passed": bool(getattr(res, "passed", False)),
                "detail": str(getattr(res, "reason", getattr(res, "explanation", ""))),
            }
        )
    return out


def compute_case_score(
    det_results: list[dict[str, Any]],
    judge_results: list[dict[str, Any]],
) -> tuple[float, bool]:
    """Compute item-level quality score in [0, 1] and all_pass using quality checks + judge criteria."""
    quality_det = [r for r in det_results if r.get("construct", "quality") == "quality"]
    all_items = quality_det + judge_results
    if not all_items:
        return 1.0, True
    passed_count = sum(1 for r in all_items if r.get("passed"))
    score = passed_count / len(all_items)
    return score, passed_count == len(all_items)
