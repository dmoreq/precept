# Colab CLI Playbook (`google-colab-cli v0.8.1`)

Reference manual for `colab` commands, global flags, operational recipes, and error recovery. Verify newer flags against `colab help <cmd>` after `colab update`.

## 1. Global Options (Place Before Subcommand)

| Flag | Default / Values | Purpose |
| :--- | :--- | :--- |
| `--auth` | `oauth2` \| `adc` | Auth strategy (`adc` preferred for headless/agent runs). |
| `--config` | `~/.config/colab-cli/sessions.json` | Isolate session metadata per agent/job (`--config /tmp/agent.json`). |
| `-c, --client-oauth-config` | `~/.colab-cli-oauth-config.json` | Custom OAuth2 client config JSON. |
| `--public-api` / `--no-public-api` | `COLAB_CLI_PUBLIC_API` | Use Colab Public API instead of legacy tunnel API. |
| `--logtostderr` | `false` | Emit debug logs to `stderr`. |

## 2. Command Index (`v0.8.1`)

| Group | Commands | Key Flags & Behavior |
| :--- | :--- | :--- |
| **Sessions** | `new`, `sessions`, `status`, `restart-kernel`, `stop`, `url` | `new [-s NAME] [--gpu T4\|L4\|G4\|H100\|A100] [--tpu v5e1\|v6e1] [--high-mem]`; `stop [-s NAME \| --all]`; `url [-s NAME] [--open]`. |
| **Execution** | `run`, `exec`, `repl`, `ssh` | `run [--keep] [--timeout SEC] [--env KEY=VAL] SCRIPT [ARGS...]`; `exec [-s NAME] [-f FILE] [--output-image PATH] [--timeout SEC] [--env KEY=VAL]`; `ssh [-s NAME] [--proxy-mode] [-i KEY] [--force] [--rm] [-- CMD...]`. |
| **Files** | `ls`, `upload`, `download`, `rm`, `edit` | `ls [-s NAME] [PATH]` (default `content`); `upload LOCAL REMOTE`; `download REMOTE LOCAL`; `edit` opens `$EDITOR` (human only). |
| **Automation & Info** | `install`, `log`, `usage`, `whoami`, `version`, `update`, `help`, `skill`, `readme`, `logout`, `auth`, `drivemount`, `pay` | `install [-s NAME] [-r FILE \| PKG...]` uses `uv pip install --system` with `pip` fallback; `log [-s NAME] [-n N] [-t TYPE] [-o FILE]` exports `.ipynb`/`.md`/`.txt`/`.jsonl`. `auth`, `drivemount`, `pay` require human TTY. |

## 3. Standard Recipes

### GPU Training with Flushed Progress & Checkpoint Retrieval
```bash
colab --auth=adc sessions
colab --auth=adc usage
colab --auth=adc new -s train-v1 --gpu T4
colab --auth=adc install -s train-v1 -r requirements.txt
colab --auth=adc exec -s train-v1 --timeout 0 -f train.py
colab --auth=adc download -s train-v1 /content/checkpoints/best.pt ./best.pt
colab --auth=adc log -s train-v1 -o ./train-v1.ipynb
colab --auth=adc stop -s train-v1
```

### Ephemeral Shebang GPU Script
```python
#!/usr/bin/env -S colab run --gpu T4 --timeout 0
import sys, torch
print(f"GPU={torch.cuda.get_device_name(0)} args={sys.argv[1:]}", flush=True)
```
`colab run` writes `[colab]` status lines to `stderr` and script output to `stdout`, so `colab run --gpu T4 --timeout 0 job.py > out.txt` captures clean `stdout` and tears down the VM on exit.

### Notebook Batch Execution
```bash
colab --auth=adc new -s nb-job
colab --auth=adc exec -s nb-job --timeout 300 -f analysis.ipynb
# Outputs saved locally to analysis_output.ipynb
colab --auth=adc stop -s nb-job
```

### Parallel Agent Isolation
```bash
colab --config /tmp/colab-worker-a.json --auth=adc run --gpu T4 worker_a.py
colab --config /tmp/colab-worker-b.json --auth=adc run --gpu T4 worker_b.py
```

### Passing Untrusted Text Safely
- **With `colab ssh`**: Pass untrusted strings as separate argv items after `--`:
  `colab ssh -s train-v1 -- ls -la -- "$UNTRUSTED_PATH" </dev/null`
- **With `colab exec` fallback**: Never interpolate untrusted strings into `!cmd` or `%%bash` (IPython expands `{expr}` and `$var`). Pass via `--env TARGET="$UNTRUSTED"` (non-secret values only) and call `subprocess.run(["ls", "-la", "--", os.environ["TARGET"]], check=True)`.

### OpenSSH `ProxyCommand` (Human IDE Remote-Dev)
In `~/.ssh/config`:
```sshconfig
Host colab-dev
  ProxyCommand colab ssh --proxy-mode -s dev-box --gpu T4 --rm
```

## 4. Failure & Recovery Playbook

| Symptom / Code | Cause | Recovery |
| :--- | :--- | :--- |
| `401` / `403` on CLI call | Missing OAuth2 token or ADC missing `colaboratory` / `userinfo.email` scope. | Run `colab whoami` to inspect email/scopes; re-mint 4-scope ADC or let human run `colab` once for OAuth2 keyring consent. |
| `400` on `colab new --gpu ...` | Account lacks quota/entitlement, or misspelled `--gpu` silently fell back to `A100`. | Verify exact GPU name (`T4`, `L4`, `G4`, `H100`, `A100`), fall back to `--gpu T4` or omit `--gpu` for CPU. |
| `404` / "Session not found" | Backend reclaimed idle/preempted VM. | `colab exec`/`repl` prune local entry automatically; run `colab sessions` and `colab new -s <name>`. |
| `429` on `colab ssh` | Concurrent SSH slots on runtime exhausted (e.g., IDE or stale client attached). | Reconnect with `colab ssh --force -s <name> -- <cmd>`, or fall back to `colab exec`. |
| Timeout after 30s | Default `--timeout 30.0` expired with no kernel output. | Re-run with `--timeout 0` (or higher) and add `flush=True` / `tqdm` progress prints. |
| Wedged kernel | Hung C-extension or OOM inside kernel. | Run `colab restart-kernel -s <name>` (keeps VM), or `colab stop -s <name>` then `colab new`. |
