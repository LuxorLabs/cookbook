# AgentBox

Run [AgentBox](https://github.com/madarco/agentbox) coding agents (`claude`, `codex`, `opencode`) in Luxor VMs. AgentBox moves your project into a dedicated VM, which it calls a box, and runs agents there in parallel with your own settings. With the [`@luxorai/agentbox-provider`](https://www.npmjs.com/package/@luxorai/agentbox-provider) plugin, every box is a Luxor VM with its own kernel, Docker inside, public preview URLs, and free pause/resume. You don't need Docker locally.

You need AgentBox **0.31.4 or later** and plugin **0.4.0 or later**, which targets provider SDK v4.

## Set it up with a coding agent

Paste this into Claude Code, Codex, Cursor, or another coding agent:

```text
Set up AgentBox with Luxor VMs for my project, following https://github.com/LuxorLabs/cookbook/tree/main/examples/agentbox-tenki.
1. Check that Node.js is 22.15 or later and that ssh and ssh-keygen are installed.
2. Install the latest @madarco/agentbox and @luxorai/agentbox-provider globally, then run agentbox plugin add @luxorai/agentbox-provider and agentbox plugin list. Ask me before installing anything globally.
3. It needs LUXOR_AUTH_TOKEN (a Luxor key starting with lx_, from https://app.luxor.ai). If it isn't set, stop and ask me to export it. Never print the key or write it to a file. Then run agentbox doctor.
4. Tell me the base-image bake is billable, and ask before running agentbox prepare --provider luxor.
5. From my project root, run agentbox create --provider luxor and tell me how to attach with agentbox luxor claude.
6. If a step fails, use the Troubleshooting table in the example's README.md.
```

## Quick start

You need:

- Node.js 22.15 or later.
- An OpenSSH client (`ssh`, `ssh-keygen`). AgentBox uses it to attach you to a box.
- A Luxor API key (`lx_...`) from [app.luxor.ai](https://app.luxor.ai). Older `tk_` keys still work.
- A git project for the agents to work on.

### 1. Install AgentBox and the plugin

```bash
npm i -g @madarco/agentbox @luxorai/agentbox-provider
agentbox plugin add @luxorai/agentbox-provider
agentbox plugin list                 # -> luxor, tenki … (SDK v4)
```

AgentBox runs plugins in-process with full access to your host and credentials, so only add plugins you trust.

### 2. Set your API key

```bash
export LUXOR_AUTH_TOKEN=lx_...       # or add it to ~/.agentbox/secrets.env
agentbox doctor                      # shows the `luxor:` group
```

The plugin reads `LUXOR_AUTH_TOKEN` (or the alias `LUXOR_API_TOKEN`) from your shell, then from `~/.agentbox/secrets.env`. The older `TENKI_AUTH_TOKEN` still works. It doesn't read `LUXOR_API_KEY` or a `luxor login` key. If no key is set, the first `prepare` or `create` prompts for one and saves it.

### 3. Bake the base image (once per workspace)

```bash
agentbox prepare --provider luxor
```

This boots a builder VM from your workspace's default base image, installs tmux, the AgentBox runtime, the coding agents, your agent settings, and MCP servers, then snapshots it and records the id in `~/.agentbox/luxor-prepared.json`. The builder is billable and has a 20 GB disk. Tail `~/.agentbox/logs/latest.log` to watch. Credentials are seeded per box, never into the image. If the snapshot is deleted or your token points at another workspace, the next `prepare` bakes again.

### 4. Create a box and start an agent

From your project's root:

```bash
agentbox create --provider luxor
agentbox luxor claude                # Claude Code inside the box
```

Your project is a git clone on a per-box branch, including uncommitted and untracked changes. If AgentBox hasn't captured an agent's login yet, log in once inside a box and later boxes reuse it. Set `box.provider: luxor` in `agentbox.yaml` to drop `--provider luxor`.

### 5. Verify the setup

From `cookbook/examples/agentbox-tenki`:

```bash
git clone https://github.com/LuxorLabs/cookbook.git
cd cookbook/examples/agentbox-tenki
npm install
node verify.mjs
```

```
✓ agentbox-tenki: plugin exposes the SDK v4 luxor provider → live boot → exec (box 42) → file round-trip → dispose
```

`verify.mjs` checks that the published plugin exposes the SDK v4 provider contract that current AgentBox loads (`create`, `start`, `reconnect`, `pause`, `resume`, `stop`, `destroy`, `exec`, `buildAttach`, `checkpoint.create`), then boots a small VM, runs a command, round-trips a file, and disposes of it. It doesn't need the AgentBox CLI and doesn't run `prepare` or `create`. It reads `LUXOR_AUTH_TOKEN`, `LUXOR_API_KEY`, their `TENKI_*` equivalents, or a `luxor login` key. You can run it before the bake to confirm your key works.

## Working with boxes

- **Push from a box** with `agentbox-ctl git push`. The push goes through the host relay, which holds your git credentials, so keys never enter the box.
- **Preview URLs.** Every exposed port gets a public HTTPS URL; `expose:` in `agentbox.yaml` and `agentbox open` work as on other providers. The in-box web proxy listens on 8080. Anyone with a URL can reach that port, so use a signed, expiring URL for anything that shouldn't stay public.
- **Checkpoints.** From the project root, `agentbox checkpoint create --name setup` snapshots a warm box live, and `agentbox create --provider luxor --snapshot setup` boots new boxes from it.
- **Pause.** `agentbox pause <box>` and `agentbox start <box>` use Luxor pause/resume: free while paused, processes intact.
- **Lifetime.** Boxes get 45 minutes unless you set `AGENTBOX_LUXOR_TIMEOUT_MS`. The host keepalive extends a box while you use it, starting from that value.

| Setting | Where | Notes |
| --- | --- | --- |
| VM size | `--size` / `box.size` | `cpu-memory[-disk]` in GB, e.g. `4-8-20` |
| Base image | `AGENTBOX_LUXOR_BASE_IMAGE` | what `prepare` layers onto (default: your workspace's) |
| Workspace | `AGENTBOX_LUXOR_WORKSPACE_ID` | defaults to the token's own scope |
| Session lifetime | `AGENTBOX_LUXOR_TIMEOUT_MS` | seeds the host keepalive loop |
| Default checkpoint | `box.defaultCheckpoint` | generic AgentBox key |

## Clean up

- `agentbox destroy <name>` removes a box. Do this before removing the plugin, or AgentBox can't manage Luxor boxes.
- `agentbox prune --provider luxor` lists boxes that AgentBox has no record of and offers to delete them. Delete a leftover `agentbox-prepare` builder from a failed bake in the [Luxor dashboard](https://app.luxor.ai).
- The baked image and checkpoint snapshots stay in your workspace until you delete them in the dashboard.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `targets provider SDK v4; this AgentBox supports …` | Update AgentBox with `agentbox self-update` and run `plugin add` again. |
| `shared runtime asset … not found` | AgentBox is too old for the plugin. Update to 0.31.4 or later. |
| `unknown provider "luxor"` | Run `agentbox plugin add @luxorai/agentbox-provider`. |
| `Luxor credentials not configured.` | Export `LUXOR_AUTH_TOKEN` or add it to `~/.agentbox/secrets.env`. `LUXOR_API_KEY` doesn't count. |
| `agentbox doctor` shows the base image `not prepared` | Run `agentbox prepare --provider luxor`. |
| A box expired mid-session | Set `AGENTBOX_LUXOR_TIMEOUT_MS` higher before `create`. |
| Attach fails, or `` `ssh-keygen` is required `` | Install OpenSSH. Per-box keys in `~/.agentbox/boxes/<session-id>/ssh/` are safe to delete. |
| ``No token. Set LUXOR_AUTH_TOKEN, or run `luxor login`.`` | `verify.mjs` found no key. Export one or run `luxor login --api-key <key>`. |
| `✗ SDK_API_VERSION is …` or `✗ providerModule.provider missing members` | The installed plugin isn't an SDK v4 build. Check the plugin's [releases](https://github.com/LuxorLabs/luxor-agentbox-provider/releases). |

Report plugin bugs at [LuxorLabs/luxor-agentbox-provider](https://github.com/LuxorLabs/luxor-agentbox-provider/issues).

## Related

- [AgentBox](https://github.com/madarco/agentbox) ([agent-box.sh](https://agent-box.sh)) and [agentbox#296](https://github.com/madarco/agentbox/pull/296)
- [`@luxorai/agentbox-provider`](https://www.npmjs.com/package/@luxorai/agentbox-provider) ([source](https://github.com/LuxorLabs/luxor-agentbox-provider))
- [Pause, snapshot, and resume](../snapshots-pause-resume/) and [Expose a port](../expose-a-port/)
- [Luxor docs](https://luxor.ai/docs)
