# Results

Solver outputs, one folder per run: `results/<configuration>/<test id>/summary.json`, with
`baseline/` and `optimized/` next to it. The site reads every run under this folder.

Per-tick runs, R840 + C6320 fleet, **release 1.7.0: every run made again on the owner's
MacBook** (Apple M4, 10 cores, 16 GB, macOS 26.6), one run at a time, with the project's
Python 3.12.13 and highspy 1.15.1, under `tools/macbook_rerun.py`
(`docs/adr/0002-macbook-rerun-water-and-model-size.md`). Settings as in 1.5.x: 60 s per tick,
a tick with no schedule solved again up to 300 s in all, 0.1 % gap, cold plates on, each
tick's warm start filled by the baseline rule. Their `summary.json` says
`thermasched_version` 1.6.0 and `git_commit` 161eae3+dirty: they were solved with the code of
release 1.6.0 before it was committed. The logs are in `logs/runs/v1.7.0/`.
6.4 Test 3b runs on the day's `_swing` scenario and is filed under the day's folder. The
1.5.x runs (GitHub Actions, and the 6.5 runs on a Mac) are in git history (`v1.5.3`); the
whole-day results of earlier releases are in `archive/results_2026-10-25_whole_day/`.

84 runs, about 58 hours: 81 finished and 3 are stuck; every check passed.

- 6 servers, light day (`servers6_light`): 15 finished, no tick at the cap. Carbon −13.0 to
  −13.4 % against the baseline (6.2 Test 2, CRAC fixed: −1.3 %; 6.4 Test 1, no moves:
  −12.2 %; 6.5 Model A −13.2 %, Model B −13.0 %).
- 6 servers, normal day (`servers6`): 15 finished, 0-26 ticks at the cap, 2 ticks extended.
  Carbon −13.2 to −14.4 % (6.2 Test 2: −2.1 %; 6.4 Test 1: −12.2 %; Model A −12.9 %,
  Model B −13.9 %).
- 6 servers, heavy day (`servers6_heavy`): 14 finished, 0-84 ticks at the cap, 13 ticks
  extended. Carbon −12.7 to −13.8 % (6.2 Test 2: −1.5 %; 6.4 Test 1: −12.2 %; Model A
  −12.3 %, Model B −13.4 %). Stuck: 6.4 Test 2 (moves chosen without temperature) at tick 138,
  with no schedule within the 60 s cap, nor in 300 s in all; it finished in 1.5.0.
- 10 servers, light day (`servers10_light`): 13 finished, 0-6 ticks at the cap, no tick
  extended. Carbon −12.7 to −13.2 % (6.2 Test 2: −1.0 %; 6.4 Test 1: −12.2 %).
- 10 servers, normal day (`servers10`): 13 finished, 0-23 ticks at the cap, 2 ticks extended.
  Carbon −12.7 to −13.5 % (6.2 Test 2: −1.3 %; 6.4 Test 1: −12.3 %).
- 10 servers, heavy day (`servers10_heavy`): 11 finished, 0-46 ticks at the cap, 16 ticks
  extended. Carbon −12.3 to −13.3 % (6.2 Test 2: −1.0 %). Stuck:
  - 6.4 Test 2 at tick 152, with no schedule within the 60 s cap, nor in 300 s in all;
  - 6.4 Test 1 (no moves) at tick 71, with no valid schedule: relaxing deadlines and allowed
    waiting, server capacity or priority alone gives a schedule.
- Against 1.5.x, carbon moves by 0.4 points at most for every run that finished in both.
  Five runs stuck in 1.5.x now finish (10 servers, heavy: 6.1 Test 1, 6.3 Test 3, 6.4 Test 3b;
  6 servers, heavy: 6.3 Test 1, 6.5 Model B).

Then 6.5 on 10 servers (issue #2): 6 runs on the same MacBook with the same settings, one at a
time, about 2 h 40 min (`logs/runs/v1.7.0/batch_sessions_7.out`): 4 finished and 2 are stuck;
every check passed. 90 runs in all, 85 finished and 5 stuck.

- Model A finished on every day, with no tick at the cap: carbon −12.8 % (light), −12.7 %
  (normal), −12.3 % (heavy) against the baseline (the Base: −12.9, −13.3, −13.0 %).
- Model B finished on the light day (−12.7 %) and is stuck on the normal day at tick 257 and
  on the heavy day at tick 205, with no valid schedule: running workloads ran slower (real
  slowdown) than the planner, which takes none, expected, and no longer fit before their
  deadlines.

Then release 1.8.0 (`docs/adr/0004-model-size-zones-horizon-and-two-servers.md`): 55 runs on
the same MacBook with the same settings, one at a time, 2026-12-05 and 06, about 10 hours
(`logs/runs/v1.8.0/batch.out`). Their `summary.json` says `thermasched_version` 1.8.0 and
`git_commit` d618c6b. All 55 finished, none stuck; every check passed. 145 runs in all, 140
finished and 5 stuck.

- 2 servers (`servers2_light`, `servers2`, `servers2_heavy`): 36 runs, every test of 6.1 to
  6.5 that applies (no 6.2: no cold plate; 6.1 Tests 1 and 3 are one run, filed as Test 1),
  1 to 2 minutes each, no tick at the cap. Carbon −14.0 to −15.1 % against the baseline on
  the light day, −14.2 to −16.2 % on the normal day, −14.3 to −16.9 % on the heavy day (6.1
  Test 2, same-zone moves, and 6.4 Test 1, no moves, save the least). 6.1 Test 1 has the
  Base's schedule on every day.
- 6.7 Tests 7c and 7d, 6 servers, normal day: 19 solves (`<test id>`, `_r2`, `_r3`; the first
  solve of the Base and of 6.1 Test 3 is their 1.7.0 run). 7c: 3-9 ticks at the cap, carbon
  −13.9 to −14.1 %. 7d: carbon −11.9 % (6 hours), −13.2 % (12 hours), −13.5 to −13.6 %
  (18 hours), 0-6 ticks at the cap. On a shorter day the check that the baseline rule gives
  `baseline_schedule.csv` does not apply (that file is the full day's); the others passed.

**Stuck runs are results.** A per-tick run stops at the first tick it cannot plan and keeps
`summary.json` (`per_tick.stuck` names the tick and the limit), `ticks.csv` and
`partial_schedule.csv` (the workloads started before that tick), with no `optimized/` folder.
They are reported as they are, not re-run.
