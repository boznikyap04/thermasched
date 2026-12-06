# Plan: per-tick re-planning

The basis for the work from 2026-10-25 on. It records what was decided, why, and what is
left to do. Where it differs from `PRD.md` or `PRD_CH6_RESULTS.md`, this file wins.

**Status (2026-10-26):** work items 1–6 done. All 39 per-tick runs on six servers (6.1–6.4,
light / normal / heavy) are solved on GitHub Actions and in `results/` on `refactor-10_25`,
pushed only to the branch `per-tick-runs`. The deployed site stays at release 1.2.1 until the
release (item 7), which needs the project owner's go. The 39 runs on ten servers (third batch,
§3) are in `results/` on `pertick-servers10`: 37 solved, 2 stuck at a tick (item 8).

---

## 1. Why the plan changed

Until now the optimizer has made **one plan for the whole day**: a single MILP over all 288
five-minute periods, solved once, with every workload's arrival and the carbon intensity of
every period known in advance (perfect foresight). This was checked on `small`:

- one HiGHS solve per optimization (9,265 columns, 10,039 rows, solved to optimality);
- lowering carbon intensity only after period 72 changed the start of 34 workloads that had
  started before period 72. A scheduler working in real time could not do that.

The thesis describes something else. Ch. I §1.3 and Ch. IV call the model a "rolling
multi-period horizon", re-solved at each scheduling interval with carried-over state, and the
T⁰ table note says the initial temperature is "updated for each run". The assumptions say the
same (numbering of `PROJECT_CONTEXT.md` §1.4):

- **5.** scheduling, assignment, server states and cooling decisions are updated each interval;
- **6.** the end-of-interval state (running workloads, thermal conditions, queued workloads)
  carries forward as the next interval's initial state;
- **10.** the grid emission factor is time-varying and known for every interval.

How often to re-solve, over what window and what carries over was never specified
(`PROJECT_CONTEXT.md` §7, E5). This plan fills that gap.

## 2. The method: per-tick re-planning, option 2A

At every tick (one 5-minute period) *t*:

1. **What the model sees.** Workloads that have arrived and not yet started; workloads
   already running, with their server and start fixed; each server's temperature at the end
   of the previous tick; the recent supply-air temperatures; the carbon intensity of every
   remaining period.
2. **What it does not see.** Workloads that arrive after *t*.
3. **Lookahead.** From *t* to the end of the planning horizon, using the known carbon
   intensity of every remaining period (assumption 10). Planning only up to the latest
   deadline among the waiting workloads gives the same decisions, because nothing known can
   run after it; it may be used as a speed-up only.
4. **What it keeps.** Only the decisions for period *t*: which workloads start now, on which
   server, the supply-air temperature of each zone and the cold-plate settings. The rest of
   the plan is discarded.
5. **Next tick.** Time moves to *t* + 1, new arrivals join, and the model solves again.

The kept decisions of all 288 ticks form the day's schedule, which the independent
evaluator scores exactly as it scores any schedule today.

| Setting | Decision |
|---|---|
| How often it re-plans | every tick (5 min); hourly re-planning is not used |
| Future workloads | unknown until they arrive |
| Carbon intensity | the true curve, known for every period (choice A); no forecast error |
| A tick with no valid schedule | the run stops and reports which limit caused it; every limit stays hard, no fallback |
| The whole-day solve | not used for results, not even as a benchmark; the same MILP is the solver inside each tick |
| Baseline | unchanged: the greedy arrival-order rule, which also has no foresight |

**Accepted consequences.**

- With no whole-day benchmark, the thesis cannot state how close per-tick gets to the best
  possible schedule.
- A run that gets stuck at a tick has no result. Heavy days are the most likely to.
- Per-tick is slower than one solve: 288 solves in sequence per run.
- The comparison with the baseline is like for like: neither knows future workloads.

## 3. The runs: 18 + 21

Six servers (2 slow, 2 mid, 2 fast) with 64 GB per server, on the light, normal and heavy day
(peak demand 30 / 60 / 85 % of the fleet's cores or memory, whichever fills first), sections
6.1 and 6.2.

| # | Section | Test | Light | Normal | Heavy |
|---|---|---|---|---|---|
| 1–3 | 6.1 | Base | ✓ | ✓ | ✓ |
| 4–6 | 6.1 | T1: same-type servers regrouped into one zone | ✓ | ✓ | ✓ |
| 7–9 | 6.1 | T2: moves only within the original zone | ✓ | ✓ | ✓ |
| 10–12 | 6.2 | Base: both cooling systems optimized | ✓ | ✓ | ✓ |
| 13–15 | 6.2 | T1: CRAC changed, cold plates fixed | ✓ | ✓ | ✓ |
| 16–18 | 6.2 | T2: cold plates changed, CRAC fixed | ✓ | ✓ | ✓ |

### Second batch: 21 runs (added 2026-10-26)

Sections 6.3 and 6.4 on the same fleet and days. Their base is the 6.1 Base of the first batch.

| # | Section | Test | Light | Normal | Heavy |
|---|---|---|---|---|---|
| 19–21 | 6.3 | T1: high safety margin, H_min 19 °C | ✓ | ✓ | ✓ |
| 22–24 | 6.3 | T2: medium safety margin, H_min 15 °C | ✓ | ✓ | ✓ |
| 25–27 | 6.3 | T3: low safety margin, H_min 5 °C | ✓ | ✓ | ✓ |
| 28–30 | 6.4 | T1: no reassignment | ✓ | ✓ | ✓ |
| 31–33 | 6.4 | T2: moves chosen without temperature | ✓ | ✓ | ✓ |
| 34–36 | 6.4 | T3a: flat carbon intensity (`--ci-flat`) | ✓ | ✓ | ✓ |
| 37–39 | 6.4 | T3b: deeper daily carbon swing (±50 %) | ✓ | ✓ | ✓ |

T3b runs on each day's `_swing` twin (`servers6_light_swing`, `servers6_swing`,
`servers6_heavy_swing`): the same workloads, carbon amplitude 0.50 instead of 0.25. Its run
folder is `<day>_swing/s4_t3b_ci_swing/`, filed under the day's folder when installed.
`tools/runlist.py` now lists all 39 runs; `--sections 6.1,6.2` gives the first batch.

### Third batch: ten servers, 39 runs (2026-10-26)

The same 13 tests × 3 days on ten servers (4 slow / 3 mid / 3 fast, regroup map
1,1,1,1,2,2,2,2,2,2, cold plates on the fast tier): `servers10_light`, `servers10`,
`servers10_heavy` (91 / 257 / 370 workloads, peak memory 30.7 / 62.0 / 85.6 %; the heavy day
repeats 33 workloads) and their `_swing` twins. `tools/runlist.py --fleet servers10` lists
them. Cap 60 s per tick, except four runs re-run at 120 s after they got stuck at 60 s (item 8).

**Not in any batch:** the 2-server fleet and the validation runs.

## 4. Where it runs: GitHub Actions

The repository is public, so GitHub-hosted runners are free: up to 20 jobs at once, 4 cores
and 16 GB per machine, 6 hours per job. The 18 runs go as 18 parallel jobs, so the batch
takes about as long as its slowest run. Each job uploads its run folder; the folders are
downloaded as a zip and unzipped into `results/`.

- **Time estimate (not measured):** 25–100 minutes per run, heavy days slowest; about 1–2 h
  for the batch.
- **Safety nets:** the per-tick mode saves its state after every tick, so a job stopped at
  6 hours can resume; one heavy run is timed first to set the per-tick solve-time cap.
- **Visibility:** workflow logs and run artifacts of a public repository are public. The
  results are meant for the public site anyway; the thesis PDFs are never in the repository.
  The jobs check out only `pyproject.toml`, `uv.lock`, `scheduler/`, `tools/` and
  `scenarios/` (no `docs/`, no README), and upload only run folders.

### How to start, resume and collect

The workflow is `.github/workflows/per-tick-batch.yml`; its run list comes from
`tools/runlist.py` (`uv run python tools/runlist.py` prints the 18 runs and their commands).
Each run is `python -m scheduler.run --scenario <scenario> --run-name <test id> <switches>
--per-tick [--tick-time-limit S] --wall-time-limit 19800`. Its id, used for job and artifact
names, is `<scenario>__<test id>`, e.g. `servers6_heavy__base`.

- **Before starting:** the three servers6 scenarios (A) and the per-tick mode (B) are merged,
  and the per-tick cap is set in `TICK_TIME_LIMIT_S` in `tools/runlist.py` (or given at start).
- **Timing confirmation (one job):** Actions → "per-tick batch" → Run workflow, on branch
  `per-tick-runs`, `batch` = `timing`: runs only `servers6_heavy__base` (6.1 Base, heavy day).
  `tick_time_limit` overrides the cap for this start.
- **The whole batch:** push to the branch `per-tick-runs` (never `main` or `release`), or Run
  workflow with `batch` = `all`. `runs` takes a list of run ids to run only those.
- **Each job** solves for up to 5 h 30 min (`--wall-time-limit`), then uploads its run folder,
  checkpoint included, as artifact `run-<id>`. Exit 0 passes, 1 passes with a warning (failed
  checks); either only if `summary.json` is there and no checkpoint is left. 5 (a crash, e.g. a
  checkpoint made by another command) fails with an error. 3 (wall-time stop) or a job stopped by its step limit fails with "needs a resume"
  and leaves a marker artifact `resume-<id>`, 4 (stuck tick) fails with an error; summary.json
  names the limit.
- **Fleet:** `fleet` (servers6 or servers10; a push runs servers6) picks the run list, for a
  start and for a resume, so a resume needs the earlier run's fleet. One batch per set of
  inputs runs at a time: a push or a start with the same inputs waits, a start with other
  inputs (e.g. other `runs` or another cap) runs alongside.
- **Resume:** Run workflow with `resume_from_run_id` = the earlier run's id (the number in its
  URL, `.../actions/runs/<id>`). With `runs` empty it resumes every job that left a
  `resume-<id>` marker; with `runs` it resumes those. Each job downloads `run-<id>` of the
  earlier run and re-runs the identical command, which continues from the checkpoint. Keep
  the same `tick_time_limit` as the earlier run. Artifacts expire after 90 days.
- **Collect:** the last job, `collect results`, merges the run folders into one artifact,
  `per-tick-results`, laid out as `results/<scenario>/<run-name>/`. After a resume it starts
  from the earlier run's `per-tick-results`, so the newest one holds every run. Download it
  from the run's page (or `gh run download <run id> -n per-tick-results -D .` in the repo
  root), and unzip it in the repo root. The job summary lists each folder as finished or not
  finished; a folder with `checkpoint/` is not finished and stays out of `results/`.

## 5. Work items, in order

1. **Rebuild the 6-server scenarios with 64 GB per server** (`servers6_light`, `servers6`,
   `servers6_heavy`): memory 66,036 MB per server, the draw stops at the target share of
   cores or memory, the baseline rules check memory. Commit them; the runners see only what
   is in the repository. Only these three are rebuilt; the 10- and 2-server fleets wait until
   they are run.
   **Done (2026-10-25).** `data/clean/` rebuilt at 64 GB; `servers6_light`, `servers6`,
   `servers6_heavy` have 45 / 132 / 210 workloads, peak memory 33.6 / 60.5 / 86.3 % and peak
   cores 16.9 / 30.5 / 43.5 % of the fleet, and a baseline with 0 late and 0 unplaced, within
   every server's cores and 66,036 MB. `small` and `small_running` are rebuilt the same way
   (79 workloads; 5 running at the start). The old 516 GB scenarios moved to
   `archive/scenarios_516GB/`; the build test covers the new ones. The data-prep notebook
   builds only these scenarios; the solver notebook starts on `servers6`, and the batch
   notebook's list is the 18 runs of §3.
2. **Build the per-tick mode.** *Built (thread B) and merged into `refactor-10_25`.*
   - the loop over ticks: build the window's problem, solve, keep period *t*, advance
     (`scheduler/pertick.py`; the MILP of `scheduler/optimize.py` is the engine of every tick);
   - only arrived, not-yet-started workloads are free; arrival, deadline and allowed delay are
     measured from the window's start (the latest start A + AD stays where it was);
   - running workloads keep their server (Eq. 29) **and their start**: they occupy the window
     from its first period, and only their remaining work counts (work credit, Eq. 38–39);
   - starting temperatures T⁰ from the previous tick (Eq. 30);
   - recent supply-air temperatures (the last hour) as fixed history, so the ramp limits
     (Eq. 35–36, 15 min and 1 h) hold across ticks (`WindowExtras.supply_history`);
   - priority (Eq. 56–57) with started workloads fixed;
   - a per-tick solve-time cap (`--tick-time-limit`, default 60 s), and the state saved after
     every tick in `<run folder>/checkpoint/`; the same command resumes;
   - the run switch `--per-tick` (`RunSettings.per_tick`, run names end in `_pertick`), the
     per-tick log `ticks.csv`, `--wall-time-limit` (exit 3), a stuck tick exits 4 and names
     its limit in `summary.json` (`per_tick.stuck`); a crash exits 5 (added at the merge, so
     it can't pass for exit 1); `summary.json` has `"mode": "per_tick"`;
   - the solver and batch notebooks have the switch (`per_tick`, `PER_TICK`), **on by
     default** there (owner's choice, 2026-10-25); the command line defaults to whole-day;
   - tests on `small` (`tests/test_pertick.py`): the evaluator accepts every per-tick
     schedule; no workload starts before it arrives and no started workload moves; a run
     stopped twice and resumed gives the same schedule as an unbroken run; a stuck tick stops
     and names the limit (tight H_min at tick 1, an impossible deadline mid-run); the ramp
     limits hold across ticks, and the history bounds a window's first periods.

   **Decisions made while building** (B):

   - *Remaining work.* Each kept period is played out with the evaluator's physics: the server
     temperatures and, for every running workload, the work delivered at the DPF it actually
     ran at. The remaining work is W minus that, and a workload ends in the period its work is
     done. The next tick's T⁰ comes from the same physics, not from the solver's T (the
     solver's cold-plate heat is at most the physical one, so the true temperature is never
     above the solver's, which is within the cap).
   - *Priority across ticks.* Pairs between waiting workloads keep their whole-day order (the
     real arrivals, not the window's). A waiting *i* may not use the server of a started *j*
     that started while *i* was waiting (A_i ≤ ST_j): on that server *j* already went first.
     Every other pair with a started workload holds by construction.
   - *Lookahead.* Always to the end of the horizon. Trimming to the latest deadline is not
     used: it is not exact (the server temperatures and the supply ramp at that deadline
     still change the cold-plate and CRAC cost after it), so it could change decisions.
   - *Starting solution.* Each tick is offered the previous tick's plan (new arrivals left
     open) instead of the whole-day mode's staged solve.
   - *B_i = 1* (only `small_running`): the workload keeps its server (Eq. 29) and starts when
     a tick starts it; from then on its start is fixed like any other.
   - *Thermal-blind placement* (6.4 Test 2): its two passes run inside each tick, pass 1 with
     70 % of the tick limit.
   - *Stuck tick.* Diagnosed in this order: a workload with no start left (deadline and wait,
     or priority when the barred servers cause it); no schedule within the tick limit
     (`tick_time_limit`, not proven infeasible); feasible with the supply free of its history
     (`supply_ramp`); otherwise one group of limits relaxed at a time, or "several limits
     together". The checkpoint is deleted (the run is over); `partial_schedule.csv` keeps the
     starts made before it.
   - *Same schedule on resume.* Exact as long as no tick stops at its time limit; a solve cut
     off by time can differ between any two runs, resumed or not.
   - *Checks.* The sum of each tick's own carbon (by the solver) must equal the evaluator's
     carbon, as for the whole-day objective; "no worse than a valid baseline" does not apply
     per tick (no foresight) and is reported as n/a.
   - *A stopped run* (exit 3) leaves `checkpoint/` and `ticks.csv` but no `summary.json`; a
     fresh run deletes an old `summary.json` of the same name so it cannot look finished.
   - `per_tick` and `tick_time_limit_s` do not decide which Chapter 6 test a run is
     (`experiments.IGNORED`), so per-tick runs show on the site as the same tests.

   **First timing** (this machine, with other threads' jobs running at the same time; the
   real timing run is item 3). Default settings, 60 s tick cap, gap 0.1 % per tick:

   | Run | Ticks | Wall time of the ticks | Ticks/s | Slowest tick | Ticks at the cap | Largest gap |
   |---|---|---|---|---|---|---|
   | `small`, base | 96 | 31 s | 3.1 | 4.2 s (tick 66) | 0 | 0.10 % |
   | `consolidated6`, base (6.1 Base) | 288 | 3,668 s (61 min) | 0.08 | 63.0 s (tick 70) | 47 | 0.43 % |
   | `consolidated6`, cold plates (6.2 Base) | 288 | 1,310 s (22 min) | 0.22 | 54.8 s (tick 1) | 0 | 0.10 % |

   Both `consolidated6` runs were cut off part-way and resumed from their checkpoint (at
   ticks 166 and 146), passed every check and are valid under the evaluator. On the base run
   the cap binds at tick 70 and in a block of ticks 149–196 with 20–32 workloads
   waiting; HiGHS overruns the cap by up to 3 s. A tick that stops at the cap still has a
   valid schedule; it only makes the run timing-dependent (see *Same schedule on resume*).
3. **Time one heavy-day run** on this machine (6.1 Base, `servers6_heavy`) and set the
   per-tick cap from it with margin; the first Actions job confirms it on the 4-core runner.
   **Done (2026-10-26).** `servers6_heavy` 6.1 Base, per-tick, 60 s cap: 288 ticks in 19.7
   min, all 288 solved to the 0.1 % gap, none at the cap; slowest ticks 49.6 s (tick 131) and
   40.0 s, 11 ticks over 20 s; up to 36 workloads waiting. Evaluator: no violations, 0 late;
   carbon 22,044 g (baseline) → 18,670 g (−15.3 %). **Cap: 60 s** (the default; the owner's
   choice). On the slower runners a few midday ticks may reach it; `ticks.csv` of each run
   shows any that did, and such a run is valid but timing-dependent.
4. **Add the GitHub Actions workflow** for the 18 jobs: a matrix of 18, resume from the
   checkpoint, upload each run folder. It starts on a push to a dedicated runs branch, so
   `main` and `release` are not touched. **Done (thread D, 2026-10-25), not run:**
   `.github/workflows/per-tick-batch.yml` and `tools/runlist.py` (`tests/test_runlist.py`),
   checked with `actionlint`; see "How to start, resume and collect" in §4. Its argv parse test
   with `--per-tick` skips until B lands.
5. **Push and start it.** This is the first step that publishes anything, and it needs the
   project owner's go.
6. **Put the results into `results/`** and check them on the local site. **Done (2026-10-26).**
   Batch 1 (Actions run 40219903101, 18 runs, 1 h 5 min) and batch 2 (run 40222465947,
   21 runs): every run finished, 0 evaluator violations, 0 late, every check passed. Ticks
   stopped at the 60 s cap with a gap over 1 %: 3–6 midday ticks in four heavy-day runs (6.1
   T1, 6.2 Base, T1, T2; gaps 15–25 %), and in 6.4 T3a (flat carbon) 3 ticks on the normal
   day and the heaviest case on the heavy day (63 ticks at the cap, gaps up to 29 %).
   The owner kept these results as they are (2026-10-26); no re-run at a higher cap.
7. **Release** with the per-tick results (version, changelog, notebooks), which replaces the
   whole-day results on the deployed site. **Prepared (2026-10-26), not pushed:** version 1.3.0, its
   changelog entry, notebooks and scenarios stamped 1.3.0 (fingerprints unchanged), the 39
   runs relabelled 1.3.0 (`relabelled_from: 1.2.1` in their provenance), and the site reads
   per-tick runs (status per tick, per-tick chart, opens on 6 servers). Pushing `main` and
   `release` needs the owner's go.
8. **Ten servers: scenarios and 39 runs** (third batch, §3). **Done (2026-10-26) on
   `pertick-servers10`, not merged.** The six `servers10*` scenarios are built by data_prep
   (baselines: 0 late, 0 unplaced, within cores and 66,036 MB) and shipped; the workflow has a
   `fleet` input. Actions runs: 40238528912 (all 39, 60 s), 40254014552 (four stuck runs again
   at 120 s, owner's choice) and 40254057648 (resume of one crashed run).
   - *Crash fixed.* `servers10_heavy` 6.2 T2 crashed at tick 58: the tick stopped at the cap
     with a schedule but before HiGHS had a bound (gap inf), which the checkpoint could not
     store. Such a tick now has no gap in `ticks.csv`, is counted in
     `per_tick.n_ticks_no_bound` and left out of `max_mip_gap`; the site shows its gap as
     unknown. The run resumed from tick 58 and finished (1 tick with no bound).
   - *Stuck at 60 s:* 6.4 T3a normal day (tick 55), and on the heavy day 6.3 T3 (tick 111),
     6.4 T2 (tick 110), 6.4 T3b (tick 106): HiGHS found no schedule within the cap. Re-run
     from the start at 120 s: 6.4 T2 and T3b heavy finished; 6.4 T3a normal (tick 55) and
     6.3 T3 heavy (tick 111) got stuck again at the same tick. These two are **reported as
     stuck** (owner, 2026-10-26): no result, the site shows the tick and the limit. Tick 55
     of 6.4 T3a solved on a laptop (warm start accepted in 1 s, optimal in 123 s), so the
     tick can be solved; on the runner it was not, within either cap.
   - *Results:* the 37 finished runs have 0 evaluator violations, 0 late and every check
     passed. Ticks at the cap: light day 0–1 (flat carbon 34), normal day 0–77, heavy day
     0–129, worst gaps up to 34 %; per run in `ticks.csv` and the summary's `per_tick`.
     Carbon against the baseline: −12.8 to −15.9 % for most tests, −1.6 to −2.8 % for 6.2 T2
     (cold plates changed, CRAC fixed).
   - *Site:* it now opens on ten servers (the first fleet with runs). Tests that read the
     whole-day 10-server runs were moved to the per-tick ones.

### Who does what

One thread per phase; this planning thread ("Plan Next Steps") coordinates and keeps this
file current.

| Thread | Work items | Starts from | Can run alongside |
|---|---|---|---|
| A: 64 GB servers6 scenarios | 1 | `refactor-10_25` | B, D |
| B: per-tick mode | 2 | `refactor-10_25`, own worktree and branch | A, D |
| D: Actions workflow | 4 | `refactor-10_25`, own worktree and branch | A, B |
| planning thread | 3, 6, 7 and merging A, B, D back | after A and B | none |

B and D both touch the run entry point (`scheduler/run.py`): D codes against the run switch
and checkpoint layout fixed at the start of B, and is merged after B. Step 5 (push) needs a
separate go.

## 6. Open items

- When to add the 2-server fleet and the validation runs. **The 2-server fleet: done**, run
  in release 1.8.0 ([ADR 0004](adr/0004-model-size-zones-horizon-and-two-servers.md)).
- Merge `pertick-servers10` (item 8) and release it; the version is not bumped there.
- The tests that read whole-day runs (`tests/test_validate.py`) now skip; they need per-tick
  runs or a rewrite.

## 7. Where things moved (2026-10-25)

| From | To | Why |
|---|---|---|
| `results/servers10/`, `results/servers6/`, `results/validation/` | `archive/results_2026-10-25_whole_day/` | whole-day results, set aside for the per-tick runs |
| `runs_staging/` | `archive/runs_staging_516GB_invalid/` | runs on 516 GB servers; invalid since the memory is 64 GB |
| top-level `logs/runs/*.log`, `runlist.txt`, `runlist_rest.txt` | `archive/logs_1.0.0/` | logs of the 1.0.0 runs; `logs/runs/` keeps one folder per release |

`results/` is empty until the per-tick runs come in. The deployed site still shows the 1.2.1
results from the `release` branch.

## 8. Decision log

All on 2026-10-25.

| Decision | Choice |
|---|---|
| Re-planning frequency | every tick (option 2); hourly (option 1) dropped |
| Carbon knowledge | the true curve (choice A); forecast error (choice B) dropped |
| A stuck tick | fail and report |
| Whole-day solve | dropped from the results, including as a benchmark |
| Lookahead | to the end of the planning horizon (assumption 10) |
| First batch | 6 servers × light/normal/heavy × 6.1 and 6.2 = 18 runs |
| Validation runs | left out for now |
| Where to run | GitHub Actions |
| Per-tick cap | 60 s, after the heavy timing run (2026-10-26) |
| Ticks stopped at the cap | results kept as solved; no re-run at 120 s (2026-10-26) |
| Deployed site | unchanged until the per-tick release |
| Whole-day results and staged 516 GB runs | moved to `archive/` |
| Scenarios to rebuild now | the three 6-server ones only |
| How the work is split | one thread per phase (A, B, D); this planning thread coordinates |
| Where to time the cap | this machine first, confirmed by the first Actions job |
| Start | A, B, D went ahead 2026-10-25; push and all 18 runs at once: go on 2026-10-26 |
| Ten servers | all 39 runs on Actions (2026-10-26) |
| 10-server runs stuck at 60 s | re-run at a 120 s cap (2026-10-26) |
| Still stuck at 120 s (6.4 T3a normal, 6.3 T3 heavy) | reported as stuck, no result (2026-10-26) |
