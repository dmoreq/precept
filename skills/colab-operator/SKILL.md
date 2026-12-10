---
name: colab-operator
description: >-
  Operate Google Colab CPU/GPU/TPU runtimes via `colab` CLI (`google-colab-cli`):
  provision sessions, run scripts/notebooks/shell commands, sync files, and export logs.
  Not for local-only workloads, Kaggle MCP, or interactive TTY flows.
risk: safe
source: google-colab-cli-v0.8.1
date_added: "2026-12-10"
---

# Colab Session Operator

Operate remote Google Colab VMs cleanly via the `colab` CLI (`uv tool install google-colab-cli` or `pip install google-colab-cli` if missing).

Load `references/colab-cli-playbook.md` for the full `v0.8.1` command matrix, copy-ready recipes (GPU training, `.ipynb`, shebangs, `--config` isolation, SSH `ProxyCommand`), and HTTP error recovery.

## When to Use
- Provisioning remote Colab CPU, GPU (`T4`, `L4`, `G4`, `H100`, `A100`), or TPU (`v5e1`, `v6e1`) sessions.
- Running local `.py` scripts, `.ipynb` notebooks, or one-shot shell commands on a Colab VM.
- Uploading inputs, downloading checkpoints/artifacts, installing VM packages, or exporting session logs.

## When Not to Use
- Local tabular/CPU workloads that fit on host hardware (**polars-duckdb**, **data-science**, **python-pro**).
- Kaggle competitions, datasets, or kernels (use Kaggle MCP when configured).
- Interactive TTY-only flows from an agent (`colab repl` without piped stdin, bare `colab ssh`, `colab auth`, `colab drivemount`, `colab edit`, `colab pay`).

## Related Skills
- Use **data-science** for EDA, validation split design, and leakage checks before remote training.
- Use **algorithm-optimization** when running multi-arm KPI ablations or neural reranker sweeps on Colab.
- Use **python-pro** for script structure, typing, and `tqdm`/flushed progress logging.
- Use **python-performance** to profile and confirm a bottleneck justifies GPU/TPU offload.
- Use **verify-and-stop** to confirm downloaded artifacts, VM teardown, and decisive checks before stopping.

## 1. Mental Model
- **Persistent Jupyter Kernel**: A session is a live kernel on a rented VM. `colab exec` reattaches to the same kernel and closes only the WebSocket on exit; imports and variables persist across `exec` calls until `colab restart-kernel` or `colab stop`.
- **Ephemeral `/content` CWD**: Every `exec`/`repl`/`run` changes directory to `/content` first. Use absolute `/content/...` paths; VM disk is destroyed on `colab stop`.
- **Fire-and-Forget CLI**: Each `colab` invocation authenticates, executes one operation, and exits. Isolate parallel agent runs with global `--config <scratch_path>`.

## 2. Authentication Preflight
- **Headless / Agent Default (`--auth=adc`)**: Pass `--auth=adc` *before* the subcommand (`colab --auth=adc sessions`). Mint ADC with all four required scopes when needed:
  ```bash
  gcloud auth application-default login \
      --scopes=openid,https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/userinfo.email,https://www.googleapis.com/auth/colaboratory
  ```
- **Interactive User Default (`oauth2`)**: Default strategy caches tokens in the OS keyring (`keyring`) via browser consent.
- **One-Shot Diagnosis**: Run `colab whoami` or read-only `colab sessions` on any `401`/`403`. Never run `colab auth` to fix CLI auth—`colab auth` injects VM-side GCP credentials for in-kernel BigQuery/GCS and requires an interactive TTY.

## 3. Execution Mode Selection

| Workload | Command Pattern | Notes |
| :--- | :--- | :--- |
| **One-shot job** | `colab run [--gpu T4] [--timeout 0] script.py [args...]` | Provisions, runs with CPython exit codes, separates `[colab]` chatter to `stderr`, auto-stops even on failure. |
| **Stateful multi-step** | `colab new -s <name>` -> `install` -> `exec -s <name> -f <file>` -> `download` -> `stop -s <name>` | Always pass explicit `-s <name>` (omitted names generate random 6-hex IDs). |
| **Remote shell** | `colab ssh -s <name> -- <cmd>` | Runs in `/content`; pass untrusted args separately after `--` and add `</dev/null` when redirecting. Fall back to `colab exec` (`!cmd` or `%%bash` + `subprocess.run(..., check=True)`) if SSH hits `429` or lacks keys. |

- **Notebooks**: `colab exec -s <name> -f nb.ipynb` executes code cells sequentially, stops on first non-zero exit, and writes `<basename>_output.ipynb` locally.
- **Plots**: Pass `--output-image <path>` on `exec`/`repl` to save PNG/JPEG outputs deterministically.

## 4. Cost, Timeout & Security Guardrails
1. **Check Before Renting**: Run `colab sessions` (reuse an idle matching VM) and `colab usage` (check compute-unit balance/rate) before allocating paid accelerators (`A100`, `H100`, `--high-mem`, TPU). Smoke-test on CPU or a small data slice first.
2. **Override the 30s Idle Timeout**: `colab exec` and `colab run` default to `--timeout 30.0` (seconds without output). Always pass `--timeout 0` (or `>= 300`) for long jobs and emit flushed stdout progress (`print(..., flush=True)` or `tqdm`).
3. **Never Pass Secrets via `--env` or Inline Code**: `colab exec` and `colab run` prepend `os.environ[KEY] = VALUE` into the executed Python source and record the full payload in plaintext under `~/.config/colab-cli/history/<session>.jsonl` (exported by `colab log -o`). Keep `--env` strictly for non-secret parameters and safe untrusted string passing.
4. **Download Before Stop**: Pull checkpoints, metrics, and outputs via `colab download -s <name> <remote> <local>` before running `colab stop -s <name>`. Use `colab stop --all` only when releasing every active session is intended.
5. **Never Invoke Interactive TTY Commands**: Do not run bare `colab ssh`, interactive `colab repl`, `colab auth`, `colab drivemount`, `colab edit`, or `colab pay` from an agent.
6. **CLI Drift Check**: After `colab update` or when using unfamiliar flags, verify options against `colab help <cmd>` or `colab skill`.

## Final Checklist
- [ ] Auth verified read-only (`colab whoami` or `colab sessions`) without allocating a VM
- [ ] Existing idle session reused or `colab usage` checked before paid GPU/TPU allocation
- [ ] Explicit `-s <name>`, `--timeout`, and flushed progress logging configured for long runs
- [ ] Zero secrets placed in `--env` flags or inline executed scripts
- [ ] Remote outputs retrieved via `colab download` / `--output-image` before teardown
- [ ] Ephemeral VM released (`colab stop -s <name>` or `colab run` without `--keep`)
