"""The MacBook batch of release 1.8.0: the 2-server runs and section 6.7's Tests 7c and 7d, one
at a time, on the machine that made the 1.7.0 re-run
(docs/adr/0004-model-size-zones-horizon-and-two-servers.md; the 1.7.0 re-run:
docs/adr/0002-macbook-rerun-water-and-model-size.md).

    caffeinate -is uv run python tools/macbook_rerun.py            # run the list, or go on with it
    uv run python tools/macbook_rerun.py --status                  # what is done, what is left
    uv run python tools/macbook_rerun.py --write-list              # write the list again
    uv run python tools/macbook_rerun.py --install                 # file finished runs in results/
    caffeinate -is uv run python tools/macbook_rerun.py --only servers2_light servers2
                                                     # one session: these days only, in this order

The list is ``logs/runs/v1.8.0/runlist.txt`` (from tools/runlist.py): the timing run first
(2 servers, normal day, Base), then every other 2-server run (sections 6.1 to 6.5 that apply,
light, normal and heavy day: 36 runs), then 6.7 on six servers, normal day: three, six and
one zone and the 6-, 12- and 18-hour day, each solved three times, and the Base (two zones,
24 hours) and 6.1 Test 3 (one zone) twice more, their first solve being the 1.7.0 run on the
site (19 runs): 55 runs. One run per line, its id and its command; a line can be removed or
added by hand. The 1.7.0 list stays in ``logs/runs/v1.7.0/runlist.txt``. All 55 ran on
2026-12-05 and 06 and are filed under ``results/``; each run's minutes are in
``logs/runs/v1.8.0/batch.out``.

Each run is solved with the project's Python (``uv run``, 3.12.13), under ``caffeinate -is``
so the Mac stays awake, with the per-tick settings of every Chapter 6 run (60 s per tick,
300 s for a tick with no schedule, 0.1 % gap) and no wall-time limit. Its output goes to
``logs/runs/v1.8.0/<id>.log`` and its results to ``_mac/results/<scenario>/<run name>/``, so
the runs on the site stay as they are until ``--install``.

Stopping is safe at any time (Ctrl-C, a crash, the lid): run the same command again. A run
with a summary.json in ``_mac/results`` is done (a stuck run too) and is skipped; a run cut
off half-way goes on from its checkpoint; a run that crashed is tried again.
"""

from __future__ import annotations

import argparse
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scheduler.experiments import configuration_of  # noqa: E402
from tools import runlist  # noqa: E402

RELEASE = "1.8.0"
LOG_DIR = ROOT / "logs" / "runs" / f"v{RELEASE}"
LIST_FILE = LOG_DIR / "runlist.txt"
RESULTS_DIR = "_mac/results"            # relative to ROOT, as written into each command
TIMING_RUN = "servers2__base"           # 2 servers, normal day, Base: the first run
PYTHON = (3, 12, 13)                    # decision M2 of ADR 0002: the project's Python, uv run
# Repeat 1 of these 6.7 setups is the 1.7.0 run of section 6.1 on six servers, normal day.
ON_THE_SITE = ("base", "s1_t3_one_zone")


def release_runs() -> list[dict]:
    """The 55 runs in batch order: the timing run, the other 2-server runs (6.1 to 6.5), then
    6.7's Tests 7c and 7d, repeat by repeat, without the runs already on the site."""
    common = dict(results_dir=RESULTS_DIR, wall_time_limit_s=None)
    two = runlist.runs("servers2", **common)
    scale = [r for r in runlist.scale_runs(**common)
             if not (r["repeat"] == 1 and r["run_name"] in ON_THE_SITE)]
    timing = [r for r in two if r["id"] == TIMING_RUN]
    return timing + [r for r in two if r["id"] != TIMING_RUN] + scale


def list_lines(runs: list[dict]) -> list[str]:
    return [f"{r['id']:<36} python -m scheduler.run " + " ".join(r["args"] + r["per_tick_args"])
            for r in runs]


def read_list(path: Path = LIST_FILE) -> list[tuple[str, list[str]]]:
    """(run id, the scheduler.run arguments) of every line of the list."""
    out = []
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        run_id, command = line.split(None, 1)
        argv = shlex.split(command)
        if argv[:3] != ["python", "-m", "scheduler.run"]:
            raise SystemExit(f"{path}: {run_id}: not a scheduler.run command")
        out.append((run_id, argv[3:]))
    return out


def _arg(argv: list[str], flag: str) -> str:
    return argv[argv.index(flag) + 1]


def run_dir(argv: list[str]) -> Path:
    return ROOT / _arg(argv, "--results-dir") / _arg(argv, "--scenario") / _arg(argv, "--run-name")


def is_done(argv: list[str]) -> bool:
    """A summary.json in the batch's results is written only when a run finishes (or gets
    stuck): a run starting afresh deletes an old one first."""
    return (run_dir(argv) / "summary.json").is_file()


def group(argv: list[str]) -> str:
    """The run's configuration key (servers6_light, servers6, ...); a _swing day's run counts
    with its day."""
    return configuration_of(_arg(argv, "--scenario"))[0].key


def only(runs: list[tuple[str, list[str]]], groups: list[str]) -> list[tuple[str, list[str]]]:
    """The runs of these configurations, a whole configuration at a time, in the order given."""
    unknown = set(groups) - {group(a) for _, a in runs}
    if unknown:
        raise SystemExit(f"Not in the list: {', '.join(sorted(unknown))}.")
    return sorted((r for r in runs if group(r[1]) in groups),
                  key=lambda r: groups.index(group(r[1])))


def _check_machine() -> None:
    """Stop unless this is the project's Python on a Mac; warn about power settings."""
    if tuple(sys.version_info[:3]) != PYTHON or Path(sys.prefix).resolve() != ROOT / ".venv":
        raise SystemExit(f"Run with the project's Python {'.'.join(map(str, PYTHON))}: "
                         f"`caffeinate -is uv run python tools/macbook_rerun.py` "
                         f"(this is {sys.version.split()[0]} at {sys.prefix}).")
    if shutil.which("caffeinate") is None:
        raise SystemExit("caffeinate not found: this batch runs on the MacBook.")
    power = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout
    if "AC Power" not in power:
        print("Warning: not plugged in. Plug in the charger before a long batch.")
    settings = subprocess.run(["pmset", "-g"], capture_output=True, text=True).stdout
    if any(line.split()[:2] == ["lowpowermode", "1"] for line in settings.splitlines()):
        print("Warning: Low Power Mode is on. Turn it off (System Settings > Battery) so "
              "the runs are timed at full speed.")


def run_all(runs: list[tuple[str, list[str]]]) -> int:
    _check_machine()
    todo = [(i, a) for i, a in runs if not is_done(a)]
    print(f"{len(runs) - len(todo)} of {len(runs)} runs done; {len(todo)} to run, one at a time.")
    failed = []
    for k, (run_id, argv) in enumerate(todo, start=1):
        log = LOG_DIR / f"{run_id}.log"
        resumed = (run_dir(argv) / "checkpoint").is_dir()
        print(f"[{k}/{len(todo)}] {run_id}" + (" (resuming)" if resumed else ""), flush=True)
        t0 = time.monotonic()
        with open(log, "a") as fh:
            fh.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} "
                     + ("resumed" if resumed else "started") + "\n")
            fh.flush()
            code = subprocess.run(["caffeinate", "-is", sys.executable, "-m", "scheduler.run",
                                   *argv], cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT
                                  ).returncode
        minutes = (time.monotonic() - t0) / 60
        word = {0: "done", 1: "done, a check failed", 4: "stuck at a tick (a result)"}.get(
            code, f"failed (exit code {code}); run the batch again to retry")
        print(f"    {word}, {minutes:.0f} min; log {log.relative_to(ROOT)}", flush=True)
        if not is_done(argv):
            failed.append(run_id)
    if failed:
        print(f"Not finished: {', '.join(failed)}. Run the same command again to retry.")
        return 1
    print("Every run is done. Next: uv run python tools/macbook_rerun.py --install")
    return 0


def status(runs: list[tuple[str, list[str]]]) -> int:
    for run_id, argv in runs:
        state = ("done" if is_done(argv) else
                 "cut off, resumes" if (run_dir(argv) / "checkpoint").is_dir() else "to run")
        print(f"{run_id:<36} {state}")
    done = sum(is_done(a) for _, a in runs)
    print(f"{done} of {len(runs)} runs done.")
    return 0


def install(runs: list[tuple[str, list[str]]]) -> int:
    """Copy every finished run to results/<configuration>/<run name>/, replacing the run there.
    6.4 Test 3b solves on the day's _swing scenario and is filed under the day's folder."""
    n = 0
    for run_id, argv in runs:
        if not is_done(argv):
            continue
        dest = ROOT / "results" / group(argv) / _arg(argv, "--run-name")
        shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(run_dir(argv), dest, ignore=shutil.ignore_patterns("checkpoint"))
        n += 1
    print(f"{n} of {len(runs)} runs filed under results/.")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tools/macbook_rerun.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--status", action="store_true", help="list what is done and what is left")
    g.add_argument("--write-list", action="store_true", help=f"write {LIST_FILE.name} again")
    g.add_argument("--install", action="store_true", help="file finished runs under results/")
    p.add_argument("--only", nargs="+", metavar="CONFIGURATION",
                   help="only these configurations (servers2_light, servers2, servers2_heavy, "
                        "servers6: the 6.7 runs), one after another in the order given")
    a = p.parse_args(argv)
    if a.write_list:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        LIST_FILE.write_text("\n".join(list_lines(release_runs())) + "\n")
        print(f"Wrote {LIST_FILE.relative_to(ROOT)}: {len(release_runs())} runs.")
        return 0
    runs = read_list()
    if a.only:
        runs = only(runs, a.only)
    if a.status:
        return status(runs)
    if a.install:
        return install(runs)
    return run_all(runs)


if __name__ == "__main__":
    sys.exit(main())
