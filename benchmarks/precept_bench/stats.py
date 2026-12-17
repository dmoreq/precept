"""Statistical inference utilities for precept-bench (no SciPy dependency)."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Sequence

import numpy as np


def _norm_ppf(p: float) -> float:
    """Inverse standard normal CDF via bisection on math.erf (precision 1e-9)."""
    if not 0.0 < p < 1.0:
        raise ValueError(f"p must be in (0, 1), got {p}")
    lo, hi = -8.0, 8.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        cdf = 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0)))
        if cdf < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def skill_balanced_mean(d: Sequence[float], skills: Sequence[str]) -> float:
    """Compute unweighted mean of per-skill means."""
    if len(d) != len(skills) or not d:
        raise ValueError("d and skills must be non-empty and equal length")
    groups: dict[str, list[float]] = defaultdict(list)
    for val, sk in zip(d, skills):
        groups[sk].append(float(val))
    return float(np.mean([np.mean(vals) for vals in groups.values()]))


def paired_signflip_pvalue(
    d: Sequence[float],
    n_perm: int = 10000,
    seed: int = 20261216,
    weights: Sequence[float] | None = None,
) -> float:
    """One-sided paired sign-flip permutation p-value for H0: mean(d) <= 0 vs H1: mean(d) > 0."""
    arr = np.asarray(d, dtype=float)
    if arr.size == 0:
        raise ValueError("d must be non-empty")
    if weights is None:
        w = np.full(arr.size, 1.0 / arr.size, dtype=float)
    else:
        w = np.asarray(weights, dtype=float)
        if w.size != arr.size or np.sum(w) <= 0:
            raise ValueError("Invalid weights")
        w = w / np.sum(w)

    obs = float(np.sum(w * arr))
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(n_perm, arr.size))
    perm_stats = (signs * arr) @ w
    exceed = int(np.sum(perm_stats >= obs - 1e-12))
    return (exceed + 1) / (n_perm + 1)


def cluster_bootstrap_ci(
    d: Sequence[float],
    clusters: Sequence[str],
    n_boot: int = 10000,
    seed: int = 20261216,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Two-stage cluster bootstrap CI (resample skills, then items within skill) for skill-balanced mean."""
    if len(d) != len(clusters) or not d:
        raise ValueError("d and clusters must be non-empty and equal length")
    grouped: dict[str, np.ndarray] = {}
    temp: dict[str, list[float]] = defaultdict(list)
    for val, cl in zip(d, clusters):
        temp[cl].append(float(val))
    for cl, vals in temp.items():
        grouped[cl] = np.asarray(vals, dtype=float)

    cluster_names = sorted(grouped)
    k = len(cluster_names)
    rng = np.random.default_rng(seed)
    boots = np.empty(n_boot, dtype=float)

    for b in range(n_boot):
        sampled_idx = rng.integers(0, k, size=k)
        cl_means = np.empty(k, dtype=float)
        for j, idx in enumerate(sampled_idx):
            arr = grouped[cluster_names[idx]]
            item_idx = rng.integers(0, arr.size, size=arr.size)
            cl_means[j] = float(np.mean(arr[item_idx]))
        boots[b] = float(np.mean(cl_means))

    low = float(np.percentile(boots, 100.0 * (alpha / 2.0)))
    high = float(np.percentile(boots, 100.0 * (1.0 - alpha / 2.0)))
    return low, high


def holm(pvals: Sequence[float]) -> list[float]:
    """Holm-Bonferroni step-down adjusted p-values preserving original order."""
    m = len(pvals)
    if m == 0:
        return []
    indexed = sorted(enumerate(pvals), key=lambda x: x[1])
    adj = [0.0] * m
    running_max = 0.0
    for rank, (orig_idx, p) in enumerate(indexed):
        val = min(1.0, (m - rank) * float(p))
        running_max = max(running_max, val)
        adj[orig_idx] = running_max
    return adj


def bh(pvals: Sequence[float], q: float = 0.10) -> tuple[list[float], list[bool]]:
    """Benjamini-Hochberg adjusted p-values (q-values) and rejection mask at FDR q."""
    m = len(pvals)
    if m == 0:
        return [], []
    indexed = sorted(enumerate(pvals), key=lambda x: x[1])
    adj = [0.0] * m
    running_min = 1.0
    for rank_rev, (orig_idx, p) in enumerate(reversed(indexed)):
        rank = m - rank_rev
        val = min(1.0, (m / rank) * float(p))
        running_min = min(running_min, val)
        adj[orig_idx] = running_min
    rejected = [val <= q for val in adj]
    return adj, rejected


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score interval for binomial proportion k / n."""
    if n <= 0:
        raise ValueError("n must be > 0")
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def noninferiority(
    d: Sequence[float],
    margin: float = -0.05,
    n_boot: int = 10000,
    seed: int = 20261216,
) -> dict[str, float | bool]:
    """One-sided 95% bootstrap non-inferiority test: lower bound > margin."""
    arr = np.asarray(d, dtype=float)
    if arr.size == 0:
        raise ValueError("d must be non-empty")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(n_boot, arr.size))
    boot_means = np.mean(arr[idx], axis=1)
    ci_low = float(np.percentile(boot_means, 5.0))
    return {
        "mean": float(np.mean(arr)),
        "ci_low_95_onesided": ci_low,
        "margin": margin,
        "passed": ci_low > margin,
    }


def cohen_kappa(a: Sequence[int | bool | str], b: Sequence[int | bool | str]) -> float:
    """Compute Cohen's kappa agreement between two equal-length label sequences."""
    if len(a) != len(b) or not a:
        raise ValueError("a and b must be non-empty and equal length")
    n = len(a)
    labels = sorted(set(a) | set(b), key=str)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    pe = sum((sum(1 for x in a if x == lbl) / n) * (sum(1 for y in b if y == lbl) / n) for lbl in labels)
    if abs(1.0 - pe) < 1e-12:
        return 1.0 if po == 1.0 else 0.0
    return (po - pe) / (1.0 - pe)


def required_n_paired(
    sd_diff: float,
    delta: float = 0.10,
    alpha: float = 0.05,
    power: float = 0.80,
) -> int:
    """Sample size per skill for one-sided paired test with normal approximation."""
    if sd_diff <= 0 or delta <= 0:
        raise ValueError("sd_diff and delta must be > 0")
    z_alpha = _norm_ppf(1.0 - alpha)
    z_beta = _norm_ppf(power)
    return int(math.ceil(((z_alpha + z_beta) * sd_diff / delta) ** 2))
