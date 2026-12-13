# Harbor

Run [Harbor](https://github.com/harbor-framework/harbor) agent evals with each trial in its own Luxor VM. Harbor, from the creators of [Terminal-Bench](https://www.tbench.ai), runs a coding agent (Claude Code, Codex, OpenCode, Goose, mini-swe-agent, Terminus, and others) against a benchmark's tasks, grades every attempt with the task's own tests, and records the trajectory. [`luxor-harbor`](https://github.com/LuxorLabs/luxor-harbor) adds Luxor Agent Cloud as a Harbor environment, so trials run in parallel, one VM each. The task's container, or its whole Docker Compose stack, runs under Docker inside the VM, and `no-network` and allowlist policies are enforced there with Harbor's own egress-control sidecar.

## Set it up with a coding agent

Paste this into Claude Code, Codex, Cursor, or another coding agent:

```text
Set up Harbor agent evals on Luxor, following https://github.com/LuxorLabs/cookbook/tree/main/examples/harbor-luxor.
1. Check that Python 3.12+ and uv are installed. Install harbor with the Luxor environment using the uv tool install command in the README (ask me before installing a global tool).
2. It needs LUXOR_API_KEY (a Luxor key starting with lx_, from https://app.luxor.ai) exported in the shell. If it isn't set, stop and ask me to export it. Never print the key or write it to a file.
3. Run the no-model smoke test: harbor run -t hello-world/hello-world -e luxor_harbor:LuxorEnvironment --agent oracle, and confirm a mean reward of 1.000.
4. Ask me which agent, model, and benchmark I want to run and how many tasks, check that the model key is set, then run it and open the results with harbor view jobs.
5. If a step fails, use the Troubleshooting table in the example's README.md. Ask me before running luxor-harbor cleanup, since it ends every Harbor session in the workspace.
```

## Quick start

You need:

- Python 3.12 or later and [uv](https://docs.astral.sh/uv/).
- A Luxor API key (`lx_...`) from [app.luxor.ai](https://app.luxor.ai). Older `tk_` keys still work.
- A model API key for the agent you run (Anthropic for Claude Code), for step 4 only.

### 1. Install Harbor with the Luxor environment

`luxor-harbor` isn't on PyPI, so it installs from GitHub, pinned to a tested commit:

```bash
uv tool install harbor \
  --with "luxor-harbor @ git+https://github.com/LuxorLabs/luxor-harbor@1d03d66b139fdf4409471f9345c8a6524bc51066" \
  --with-executables-from luxor-harbor
```

This gives you `harbor` (0.25.x, which `luxor-harbor` pins) with the Luxor environment, plus the `luxor-harbor` command for snapshots and cleanup.

To work from this folder instead, with the same pin:

```bash
git clone https://github.com/LuxorLabs/cookbook.git
cd cookbook/examples/harbor-luxor
uv venv --python 3.12 && uv pip install -r requirements.txt
source .venv/bin/activate
```

**Which Harbor version?** `luxor-harbor` pins `harbor>=0.25.0,<0.26`, and both commands above install a matching Harbor. Use Harbor's own example tasks and docs from the 0.25 release. If you installed an older Harbor for an earlier version of this example, run the `uv tool install` command again with `--force`.

### 2. Set your API key

```bash
export LUXOR_API_KEY=lx_...   # LUXOR_AUTH_TOKEN also works
```

`harbor run` reads the key from the environment only and exits in preflight without it. A `luxor login` key isn't enough, except for `verify.py`.

### 3. Run one trial with no model

```bash
harbor run -t hello-world/hello-world -e luxor_harbor:LuxorEnvironment --agent oracle
```

The `oracle` agent runs the task's reference solution, so no model key is needed. It creates a VM, runs and grades the task, prints a mean reward of `1.000`, and terminates the VM in under a minute.

### 4. Run a benchmark with an agent

```bash
export ANTHROPIC_API_KEY=sk-ant-...
harbor run -d terminal-bench@2.0 -e luxor_harbor:LuxorEnvironment \
  --agent claude-code --model anthropic/claude-opus-4-1 \
  --n-concurrent 16 -l 10
harbor view jobs
```

This runs Claude Code on the first 10 Terminal-Bench 2.0 tasks, 16 at a time. Drop `-l` to run all 89. `--ae KEY=value` passes extra variables to the agent. Results go to `jobs/`, and `harbor view` serves a local browser for the trajectories.

The same run as a job config, [`job.yaml`](job.yaml), run with `harbor run -c job.yaml`:

```yaml
# Claude Code on the first 10 Terminal-Bench 2.0 tasks, one Luxor VM per trial.
#
#   export LUXOR_API_KEY=lx_...
#   export ANTHROPIC_API_KEY=sk-ant-...
#   harbor run -c job.yaml
n_concurrent_trials: 16
environment:
  import_path: luxor_harbor:LuxorEnvironment
  delete: true
agents:
  - name: claude-code
    model_name: anthropic/claude-opus-4-1
datasets:
  - name: terminal-bench
    version: "2.0"
    n_tasks: 10 # remove to run all 89 tasks
```

With the `oracle` agent on all 89 Terminal-Bench 2.0 tasks, 79 pass on Luxor. The other 10 fail because of the tasks themselves; the [luxor-harbor README](https://github.com/LuxorLabs/luxor-harbor#terminal-bench-20-results) lists each reason.

### 5. Verify

```bash
node verify.mjs        # or: .venv/bin/python verify.py
```

```
✓ harbor-luxor: LuxorEnvironment loads → harbor run hello-world (oracle) on a Luxor VM → reward 1.0 → session terminated
```

`verify.py` uses the folder's `.venv`. It checks that `luxor_harbor:LuxorEnvironment` loads, runs step 3, asserts a reward of `1.0`, and checks that the trial's session (tagged `harbor`) was terminated. The last word may read `terminating` if the VM is still shutting down. It takes about 45 seconds and reads `LUXOR_API_KEY`, `LUXOR_AUTH_TOKEN`, or a `luxor login` key.

## Run a Compose task and an allowlist task

Harbor ships example tasks for both. Clone Harbor at the release `luxor-harbor` pins and run each with the `oracle` agent:

```bash
git clone --depth 1 --branch v0.25.0 https://github.com/harbor-framework/harbor.git harbor-src

# Docker Compose: an MCP server runs as a second service next to `main`
harbor run -p harbor-src/examples/tasks/hello-mcp \
  -e luxor_harbor:LuxorEnvironment --agent oracle

# Allowlist: example.com and 1.1.1.1 are reachable, github.com and 8.8.8.8 are not
harbor run -p harbor-src/examples/tasks/network-policy-matrix/static/e-allowlist \
  -e luxor_harbor:LuxorEnvironment --agent oracle
```

Each prints a mean reward of `1.000`. For the Compose task, the whole stack runs under Docker Compose inside one VM, and Harbor's commands and file transfers go to the `main` service. For the allowlist task, the task's own tests check that only the allowed hosts are reachable, in both the agent and verifier phases.

## How each trial runs

1. Create a Luxor session sized to the task's CPU, memory, and storage (2 vCPU and 4 GB if unset), tagged `harbor` with the Harbor session id in its metadata. Fractional CPU requests round up to whole vCPUs.
2. Install and start Docker (about 12 s on the base image).
3. Pull the task's image, or build its Dockerfile in the VM. Compose tasks start their whole stack with `docker compose`.
4. If any phase uses an allowlist (or, in a Compose task, `no-network`), start Harbor's egress-control sidecar and put the task's containers behind it.
5. Route Harbor's `exec` and file transfers into the container with `docker exec` and `docker cp`.
6. Terminate the session when the trial ends, pass or fail.

### Environment options

Pass with `--ek key=value` or under `environment.kwargs`.

| Option                  | Default                                               |                                                                                                                             |
| ----------------------- | ----------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `max_duration_sec`      | `7200`                                                | Hard VM lifetime, so a crashed run can't leak a VM. Must cover build + agent + tests, and is capped by the workspace limit. |
| `disk_size_gb`          | task storage + 30 GB, min 50                          | VM disk, which also holds the image layers.                                                                                 |
| `snapshot_id` / `image` | `LUXOR_HARBOR_SNAPSHOT_ID`, else the Luxor base image | Start from a snapshot or a Luxor image (one or the other).                                                                  |
| `base_url`              | `LUXOR_API_ENDPOINT` or `https://api.luxor.ai`        | Luxor API endpoint.                                                                                                         |

### What's supported

| Feature                                                                               | Status                                                   |
| ------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| Prebuilt `docker_image` tasks (all of Terminal-Bench 2.0)                             | Yes                                                      |
| Dockerfile tasks (built in the VM)                                                    | Yes                                                      |
| `docker-compose.yaml` tasks (the stack runs in the VM)                                | Yes                                                      |
| `network_mode = "no-network"`, including switching between phases                     | Yes                                                      |
| `network_mode = "allowlist"`, including switching between phases and in Compose tasks | Yes: hostnames, `*.` wildcards, IPv4 addresses and CIDRs |
| IPv6 entries in `allowed_hosts`                                                       | No; rejected before the VM starts                        |
| Fractional CPU requests                                                               | Rounded up to whole vCPUs                                |
| GPUs, Windows containers                                                              | No                                                       |
| Up to 16 vCPU, 64 GB memory, 100 GB disk per trial                                    | Larger requests are rejected, not shrunk                 |

In Compose tasks, `no-network` and allowlists apply to `main` and to every service that declares neither `network_mode` nor `networks`. Those services share the sidecar's network namespace and reach each other on `localhost`; services that declare their own networking keep it and aren't restricted. A Compose task whose phases are all `public` starts without the sidecar, so it can't switch to a restricted policy during the trial.

Allowlists use the same egress-control sidecar as Harbor's local Docker environment, running inside the VM. It lets the task's containers reach only the allowed hostnames and IP ranges, while the VM itself stays unrestricted, so image pulls, builds, and package installs during setup still work. The sidecar adds about 4–8 s to each trial that uses it, and up to about 12 s to a Compose task. Single-container tasks that only use `public` or `no-network` don't start it.

## Start trials faster from a snapshot

Bake Docker, Docker Compose, and the egress-control sidecar's image into a [snapshot](https://luxor.ai/docs/sandbox/snapshots) once per workspace:

```bash
luxor-harbor prepare
export LUXOR_HARBOR_SNAPSHOT_ID=<printed snapshot id>
```

Trials then start from that snapshot unless you pass `image` or `snapshot_id`. On Terminal-Bench this cut median environment setup from 28 s to 19 s. Run `prepare` again after upgrading `luxor-harbor`, so the snapshot has what the new version needs.

## Clean up an interrupted run

VMs stop at `max_duration_sec` (2 hours by default) even if Harbor is killed, or if you run with `--no-delete` / `delete: false`. To end them sooner:

```bash
luxor-harbor sessions   # list active Harbor sessions
luxor-harbor cleanup    # terminate them
```

`cleanup` terminates every active session tagged `harbor` in the workspace, including other jobs' and leftover `prepare` VMs.

## Troubleshooting

| Problem                                                                                                                                                                                                                                                                         | Fix                                                                                                                                                                                        |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `Luxor requires LUXOR_API_KEY (or LUXOR_AUTH_TOKEN) holding a key that starts with lx_ or tk_. …`                                                                                                                                                                               | Export a Luxor API key as `LUXOR_API_KEY` in the shell that runs `harbor`.                                                                                                                 |
| ``No token. Set LUXOR_API_KEY, or run `luxor login`.``                                                                                                                                                                                                                          | `verify.py` found no key. Export one or run `luxor login --api-key <key>`.                                                                                                                 |
| `ModuleNotFoundError: No module named 'harbor'` from `node verify.mjs`                                                                                                                                                                                                          | Create the `.venv` here and install `requirements.txt`, or set `PYTHON`.                                                                                                                   |
| `Task asks for N CPUs; Luxor VMs have at most 16.` (or memory over 64 GB, disk over 100 GB)                                                                                                                                                                                     | Lower the request with `--override-cpus` / `--override-memory-mb`, or set `--ek disk_size_gb=<n>` (up to 100).                                                                             |
| `network_mode='allowlist' with IPv6 addresses is not supported …` (or `IPv6 CIDR ranges`)                                                                                                                                                                                       | Luxor VMs have no IPv6 egress. Use hostnames or IPv4 entries.                                                                                                                              |
| `This Luxor VM cannot enforce network allowlists: the egress-control sidecar's nftables rules failed to load (…)`, or `The egress-control sidecar stopped before applying the initial network policy: …` (in Compose tasks, `docker compose up failed` with the sidecar's logs) | The VM kernel rejected the sidecar's firewall rules, so the trial stops before the agent runs instead of running unrestricted. Contact support with the sidecar output the error includes. |
| `Pass at most one of image and snapshot_id.`                                                                                                                                                                                                                                    | Pass one.                                                                                                                                                                                  |
| `Luxor session for <trial> is '<STATE>', expected terminated`                                                                                                                                                                                                                   | Check with `luxor-harbor sessions`; end it with `luxor-harbor cleanup`.                                                                                                                    |

To run one model through several harnesses and compare them, see [`luxor-harness-evals`](https://github.com/LuxorLabs/luxor-harness-evals). If your tasks run fine in local Docker and you don't need a VM per trial, Harbor's default environment needs no Luxor key.

## Related

- [Harbor on Luxor](https://luxor.ai/docs/sandbox/harbor) in the Luxor docs
- [`luxor-harbor`](https://github.com/LuxorLabs/luxor-harbor) and [Harbor](https://github.com/harbor-framework/harbor)
- [Pause, snapshot, and resume](../snapshots-pause-resume/) and [Run code with Python](../run-code-python/)
