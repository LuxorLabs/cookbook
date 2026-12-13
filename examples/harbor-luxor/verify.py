"""
Verify the Harbor walkthrough without a model key:
  1. `luxor_harbor:LuxorEnvironment` loads and is a Harbor environment, and
  2. a real Harbor trial runs on Luxor: Harbor's hello-world task with the
     `oracle` agent (the task's reference solution), graded by the task's own
     tests -> reward 1.0, and the trial's Luxor session is terminated after.
"""
import asyncio, glob, importlib, json, os, re, shutil, subprocess, sys, tempfile  # noqa: E401

from harbor.environments.base import BaseEnvironment
from luxor_ai import AsyncClient

IMPORT_PATH = "luxor_harbor:LuxorEnvironment"


def cfg(key):
    try:
        text = open(os.path.expanduser("~/.config/luxor/config.yaml")).read()
        return re.search(rf"^{key}:\s*(.+)$", text, re.M).group(1).strip()
    except (OSError, AttributeError):
        return ""


token = os.environ.get("LUXOR_API_KEY") or os.environ.get("LUXOR_AUTH_TOKEN") or cfg("auth_token")
if not token:
    print("No token. Set LUXOR_API_KEY, or run `luxor login`.")
    sys.exit(1)
# luxor-harbor only reads the environment, not the `luxor login` file.
os.environ["LUXOR_AUTH_TOKEN"] = token


async def session_state(trial_name):
    sessions = await AsyncClient().list(tags=["harbor"], include_terminated=True)
    for s in sessions:
        # Harbor names the environment session `<trial>__env`.
        sid = s.info.metadata.get("harbor_session_id", "")
        if sid == trial_name or sid.startswith(trial_name + "__"):
            return s.info.state
    return None


try:
    module, name = IMPORT_PATH.split(":")
    env_cls = getattr(importlib.import_module(module), name)
    assert issubclass(env_cls, BaseEnvironment), f"{IMPORT_PATH} is not a Harbor environment"

    harbor = os.path.join(os.path.dirname(sys.executable), "harbor")
    if not os.path.exists(harbor):
        harbor = shutil.which("harbor") or "harbor"
    with tempfile.TemporaryDirectory() as jobs:
        cmd = [harbor, "run", "-t", "hello-world/hello-world",
               "-e", IMPORT_PATH, "--agent", "oracle", "-o", jobs]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        if r.returncode != 0:
            raise RuntimeError(f"harbor run exited {r.returncode}:\n{(r.stdout + r.stderr)[-2000:]}")

        trials = glob.glob(os.path.join(jobs, "*", "hello-world__*", "result.json"))
        if len(trials) != 1:
            raise AssertionError(f"expected 1 trial result, found {len(trials)}")
        with open(trials[0]) as f:
            trial = json.load(f)
        reward = ((trial.get("verifier_result") or {}).get("rewards") or {}).get("reward")
        if trial.get("exception_info") or reward != 1.0:
            raise AssertionError(f"reward {reward!r} (expected 1.0), exception_info: {trial.get('exception_info')}")

    state = asyncio.run(session_state(trial["trial_name"]))
    if state not in {"TERMINATING", "TERMINATED"}:
        raise AssertionError(f"Luxor session for {trial['trial_name']} is {state!r}, expected terminated")

    print(f"✓ harbor-luxor: LuxorEnvironment loads → harbor run hello-world (oracle) on a Luxor VM → reward {reward} → session {state.lower()}")
except Exception as e:  # noqa: BLE001
    print(f"✗ {type(e).__name__}: {e}")
    sys.exit(1)
