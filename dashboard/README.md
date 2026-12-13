# Dashboard: viewing results

The dashboard (the "site") shows the five Chapter 6 scenarios, 6.1 to 6.5, for 10, 6 and 2
servers, each on a light, normal and heavy day (peak demand at 30, 60 and 85 % of the fleet's
cores or memory, whichever fills first), from the runs saved under `results/`: the scenario pages, the charts
and key results of each test against its Base, and every CSV those runs wrote. It only reads
files.

The fleets have three speed tiers of two server models: slow, Dell PowerEdge R840 at 2.1 GHz;
mid, R840 at 2.4 GHz; fast, C6320 at 2.6 GHz, the only servers with a cold plate (all are
cooled by the CRAC). 10 servers are 3 slow, 4 mid and 3 fast; 6 servers 2 / 2 / 2; 2 servers
two mid. The site takes each tier's frequency from `TIERS` in `scheduler/experiments.py`, and
the model of each server from the `model` column of the scenario's `servers.csv` when it has
one (scenarios built before release 1.4.0 have none).

## 1. Start the dashboard

From the repository root (after `uv sync`, see the [main README](../README.md#setup)):

```sh
uv run streamlit run dashboard/app.py
```

The dashboard opens in your browser at <http://localhost:8501>. Press `Ctrl+C` in the
terminal to stop it.

## 2. Put results in the right folder

The dashboard finds a run only when its `summary.json` is at this location:

```
results/
└── <folder>/                   the scenario's name: servers10, servers10_light,
                                servers10_heavy, servers6, ..., servers2_heavy
    └── <run-name>/             any name; the site names a Chapter 6 run by its test
        ├── summary.json        required
        ├── comparison_period.csv
        ├── baseline/
        │   ├── schedule.csv, period.csv, server_period.csv, zone_period.csv
        │   └── compliance_servers.csv, compliance_zones.csv, compliance_workloads.csv, ...
        └── optimized/          same files as baseline/, and reassignment.csv
                                (missing if there was no optimized schedule)
```

A run shows on the site when it was solved on one of the configurations' scenarios: the normal
day of 10 servers is `servers10` (earlier `thesis10`), its light and heavy days
`servers10_light` and `servers10_heavy`, and each has a `_swing` twin for 6.4 Test 3b; the
same for `servers6` (earlier `consolidated6`) and `servers2` (two mid servers). The list is in
`scheduler/experiments.py`, and every one of these scenarios is in `scenarios/`. A run
is matched to its test by its settings, not its folder name, so a run made in the batch
notebook shows under its test too.

**If you ran the model yourself**, you don't need to do anything.
`uv run python -m scheduler.run ...` (see the [solver guide](../scheduler/README.md)) and the
notebooks write this structure for you.

**If you got a zip from the thesis group** (the notebooks write one to `exports/`):

1. Unzip it into `results/`. You get `results/<scenario>/<run>/summary.json`, plus the
   scenario's `servers.csv` and `carbon.csv` next to the run folders.
2. Restart the dashboard, or reload the page.
3. Optionally move the run to `results/<configuration>/<test id>/` to match the others, for
   example `results/servers10_light/s3_t1_hmin_high/`. The test ids are in
   `scheduler/experiments.py`.

**Common mistakes**

- **Extra folder level.** Unzipping often adds one, for example
  `results/servers6/my_run/my_run/summary.json`. Move the inner folder up a level.
- **No scenario folder.** Putting the run directly in `results/my_run/` doesn't work.
  It must be inside a folder.
- **Scenario missing from `scenarios/`.** The dashboard reads the server names and the
  clock times from `scenarios/<scenario>/`, else from `servers.csv` and `carbon.csv` in
  `results/<scenario>/`, next to the run folders (where an unzipped run zip puts them). If
  neither has them, servers show as "server 1, 2, ..." and the clock starts at 00:00.

## 3. Use the dashboard

The sidebar lists the pages. On every page but the Overview, pick the configuration at the
top: **10 servers**, **6 servers** or **2 servers**. The choice stays the same when you go to
another page, and the browser URL keeps it (`?config=servers6`), so a link opens the same
view. *Test charts* keeps its scenario, test and topic the same way
(`?section=6.4&test=Test+3b&topic=Workloads`).

| Page | What it shows |
|---|---|
| **Chapter 6 › Overview** | which test has a run in each configuration (per-tick runs: ✅ every tick solved, ⏱ ticks stopped at the per-tick cap with the worst tick's gap, ⛔ stuck at a tick with no schedule or with work left after the last tick; whole-day runs: ✅ proven best, ⏱ stopped at the time limit with its gap; · not run yet, – not run in this release, n/a not applicable), a note listing the stuck runs and why they stopped, and every result of every configuration in one table, downloadable as CSV, with each run's electricity cost (₱), water pumped round the cold-plate loop and water used up (L), water cost (₱, the water pumped at ₱0.11318/L), run time, average and longest tick, model size and machine |
| **Chapter 6 › 6.1 to 6.5** | one page per scenario, with its question and goal. For a configuration: its servers (tier, model and frequency), the Base next to each test, one row per measure the scenario asks for (with the change against the Base on request), a chart, per-server figures (server model when the scenario names it; utilization, temperature, headroom, DPF, periods slowed, workloads run) and, for 6.1 and 6.4, every workload's original and new server and zone; 6.1 also draws the CRAC electricity over the day of Test 3 (one zone) against the Base's two zones together. Electricity cost and water join every scenario's table. *Across configurations*: one measure for every configuration and test, as a table and a chart. Everything downloads as CSV |
| **Chapter 6 › 6.6 Cost and carbon** | for every fleet and day, the carbon-minimizing schedule (Test 6b, the Base) beside the least-loaded baseline: electricity (kWh and ₱ at ₱15.2489/kWh), water pumped round the cold-plate loop and its cost (₱0.11318/L), both costs together and carbon, as charts and a table of what 6b saves; Test 6a (cost only) is marked as to come. The table downloads as CSV |
| **Chapter 6 › 6.7 Model size** | solve time against the number of workloads (7a, the Base of each day) and servers (7b, the normal-day Base of each fleet), read from the runs above; against the number of cooling zones (7c) and the length of the day (7d) on six servers, normal day, from runs of their own, each setup solved three times and drawn as the median with the shortest-to-longest range, with the average solve per tick against the day's length; the average and longest tick, and the solve time of every test. Each run is marked by how it ended (every tick reached the gap, some ticks hit the cap, stuck); each table downloads as CSV |
| **Chapter 6 › Round-robin baseline** | the round-robin baseline (servers take turns 1, 2, ..., skipping a server without room; nothing optimized, cooling fixed as in the least-loaded baseline) beside the least-loaded baseline and the Base's optimized schedule: carbon, electricity by part and its cost (₱), waiting and completion times, makespan, temperatures, the lowest DPF, servers slowed, missed deadlines, unplaced workloads and scheduling runtime, downloadable as CSV; then the round-robin schedule as a Gantt chart, its per-server figures and its temperature heatmap. It reads the baseline-only runs `baseline_round_robin` and `baseline_least_loaded` of the configuration picked at the top (every fleet and day has both); a configuration without them says so |
| **Test charts › Charts and key results** | one test of one configuration: pick the scenario, then the test (Base, Test 1, ...). It shows the run's settings, its key results (carbon, energy, hottest server, lowest headroom, missed deadlines, workloads moved) with their change against the Base of its scenario; electricity cost, water pumped round the cold-plate loop, water used up and water cost, with kWh and ₱ of each part for the baseline and the optimized schedule; the solver's outcome with the run time, average and longest tick, model size and machine; and the run's self-checks. Then one topic at a time: **Servers** (utilization, temperature, headroom, effective capability, IT power and DPF per server, and a temperature heatmap), **Cooling** (CRAC supply temperature and energy per zone; coolant and flow of the cold plates), **Energy and carbon** (energy by component, carbon and carbon intensity per period) and **Workloads** (a Gantt chart with filters). The Base's optimized schedule is drawn dashed; switch it off with *Base dashed*. When a test has the same schedule as the Base, the page says so |
| **Outputs › Output files** | every CSV of a run, as the run wrote it: pick the configuration, the run (named by its test; the validation runs `v_…` and older solves of a test come after) and the file; a stuck run opens on its `partial_schedule.csv`. Each file downloads as it is. A warning shows if the run was solved on a different build of its scenario than the one in `scenarios/` |

6.2 needs a server with a cold plate (a fast server: a C6320 at 2.6 GHz), so it does not
apply to 2 servers. When several runs match one test, the newest is used; a later solve of
the same inputs (6.7's repeats, `repeat` 2 or 3) only when the test has no first solve.

6.5 (ablation) shows Model A (starts on arrival, planner without the thermal slowdown),
Model B (flexible starts, planner without the slowdown) and Model C, in that order. Model C
is the full model: it is the Base, the same run as the Base of 6.1 to 6.4, not a separate
run, and the page says so in a note. Changes on the page are against Model C. Elsewhere the
site names that run "Base", noting that it is Model C in 6.5: the overview has one row for it,
*Base (every section; Model C in 6.5)*, and the run picker calls it *Base (also 6.5 Model C)*.
6.5's measures are carbon; electricity, total and by component; average and
longest completion time, waiting and execution time; missed deadlines; the highest
temperature, the server periods above the 75 °C slowdown onset and above the thermal cap,
and the lowest DPF. Its per-server table opens on the workloads each server ran. A test
without a run shows as *not run yet*, with "–" for its measures.

Every comparison is with the Base test of the same scenario and configuration, shared by
every section. Cold plates are on in every run, so the Base has both cooling systems
optimized and is also 6.2's reference. The
heuristic baseline schedule each run also writes (`baseline/`) is on *Output files* only.
A test can end with the same optimized schedule as the Base (in the per-tick runs, 6.1
Tests 1 and 3 on the six-server light day; on 2 servers, 6.1 Test 1 on every day and most
tests on the light day), so their charts look the same; the scenario page and *Test charts*
say when that happens. For a per-tick run, *Test charts* also shows the solve time of every
tick and how many stopped at the per-tick cap.

**Stuck runs.** A per-tick run stops at the first tick it cannot plan: either the solver found
no schedule for that tick within the per-tick cap (a schedule may exist), or no valid schedule
exists for it (the run names the limits that cause it). A 6.5 model, which plans without
the slowdown, can also stop when a running workload falls so far behind its plan that it
can no longer meet its deadline, or because work is left after the last tick: every tick
then had a schedule (its row in `ticks.csv` has a normal status), and the site says *work
left after the last tick*. Such a run is a result, not a missing
one: it keeps `summary.json`, `ticks.csv` and `partial_schedule.csv` (the workloads started
before the stuck tick), but has no full-day schedule. The overview and the scenario pages show
it as stuck at its tick, with blank measures and no bars or per-server figures; *Test charts*
says at which tick (and local time) and why it stopped, what it keeps, and charts the solve
time of every tick up to it. A configuration with no run at all (in release 1.5.3, the 2-server
fleet) shows as *not run in this release*.

Most charts are interactive. Hover for values, drag to zoom, and double-click to reset.

The model checks of `results/validation/` (`dashboard/views/validation.py`) are kept off the
site. To show them again, add their page to the list in `dashboard/app.py`.

## 4. View another folder

To set old results aside without deleting them, move them into a dated folder under
`archive/`, keeping the same `<folder>/<run-name>/` structure. The runs taken off the site
when the Chapter 6 runs were renamed are in `archive/results_2026-10-25/`, and the whole-day
runs set aside for per-tick re-planning ([`docs/PLAN.md`](../docs/PLAN.md)) in
`archive/results_2026-10-25_whole_day/`.

To view any folder with that structure, point the dashboard at it:

```sh
# macOS / Linux
THERMASCHED_RESULTS_DIR=archive/results_2026-10-25 uv run streamlit run dashboard/app.py
```

```powershell
# Windows PowerShell
$env:THERMASCHED_RESULTS_DIR = "archive/results_2026-10-25"
uv run streamlit run dashboard/app.py
```

Only runs of the configurations' scenarios show (see section 2). If the scenarios are stored
somewhere other than `scenarios/`, set `THERMASCHED_SCENARIOS_DIR` the same way.

## 5. Deploy on Streamlit Community Cloud

The deployed dashboard shows the runs committed to `results/`.

**Set up once** (at <https://share.streamlit.io>, signed in with the GitHub account that
owns the repository):

1. *Create app* › *Yup, I have an app*.
2. Repository `boznikyap04/thermasched`, branch **`release`**, main file path
   `dashboard/app.py`. The site follows the release branch, not `main`, so work in progress
   never reaches the thesis group (see
   [Releasing an update](../README.md#releasing-an-update)). If the app already runs from
   `main` and its settings don't offer a branch change, delete it and deploy it again from
   `release`.
3. Under *Advanced settings*, keep Python 3.12 (the default) or later, then *Save*.
4. Deploy. Community Cloud installs `dashboard/requirements.txt` (it looks next to
   `app.py` before the repository root, so the root `uv.lock` is not used): Streamlit,
   pandas, plotly and numpy only. The theme comes from `.streamlit/config.toml`.

The repository is private, so the app is private too: only you see it until you invite
viewers by email (*Share* at the top right of the app, or *App settings › Sharing*). A
Community Cloud account can have only one private app at a time.

**Add a run for good** (the thesis group sends you zips for this; they can't commit):

1. Get the zip: `solver.ipynb` writes `exports/<scenario>__<run>.zip`, `batch.ipynb` writes
   `exports/batch.zip`.
2. Unzip it into the repository's `results/` folder (section 2).
3. Open it on the local dashboard's *Output files* page. If it warns that the run was solved
   on a different scenario build, it isn't comparable with the other runs of that scenario:
   ask which settings or data were used before adding it.
4. Commit and push `main`, then `git push origin main:release`. Community Cloud redeploys the
   app with the new run within a few minutes.

## Troubleshooting

| Problem | Fix |
|---|---|
| A test shows "not run yet" | Check the folder structure in section 2 and that the run's scenario is one of the configurations', then reload the page. The dashboard caches what it has read; a new run folder clears it |
| Servers show as "server 1, 2, ..." | Add the run's scenario folder to `scenarios/` |
| A test's figures show "–" | The run had no optimized schedule (infeasible or no solution). Its status is in the table |
| Port 8501 already in use | Another dashboard is running. Stop it, or add `--server.port 8502` to the command |
