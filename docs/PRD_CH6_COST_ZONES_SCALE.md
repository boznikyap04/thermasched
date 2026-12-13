# PRD: one cooling zone (6.1 Test 3), model size (6.7), runtime, electricity and water, one-machine re-run

**Status (2026-11-25):** approved by the owner, revision 3. Work starts on release 1.6.0 and the
re-run's preparation; it stops before the MacBook batch starts. **6.6 (cost against carbon) is
on hold** (§8). The decisions in §9 take their recommendation; W2 stays open.
**Superseded in part:** for 6.7 Tests 7c and 7d (S1, D4, §6.2) and the 2-server fleet (7b, D3),
by [ADR 0004](adr/0004-model-size-zones-horizon-and-two-servers.md): release 1.8.0 runs 3 and
6 zones, the 6-, 12- and 18-hour day, three solves each, and the 2-server fleet; its 55 runs
are in `results/`. For 6.6 (D1, §8) and the water price (W1, W2), by
[ADR 0005](adr/0005-section-6-6-cost-and-water.md): 6.6 is on the site, and water is priced at
₱0.11318/L on the water pumped round the cold-plate loop.
**Source:** the thesis group's guide of 2026-11-23,
[`references/thesisb_11-23.pdf`](references/thesisb_11-23.pdf), and the owner's requests of
2026-11-25.

## 1. Scope

| Item | Here | Model change? | Runs |
|---|---|---|---|
| Electricity and water on the site: how much was used, and what it cost | §3 | none: computed from stored results | none |
| Runtime figures on every run | §4 | a few more numbers recorded per run | none |
| 6.1 Test 3: all servers in one cooling zone (guide item "1c") | §5 | none: the `zone_map` switch already does it | 6 |
| 6.7: model size against solve time | §6 | none for the core; a scenario builder for the extras | none for the core |
| Every run made again on one machine, the owner's MacBook | §7 | none | 84 |
| 6.6: electricity cost against carbon | §8 | — | on hold |

Decided on 2026-11-25:

| # | Decision |
|---|---|
| D1 | 6.6 is on hold. |
| D2 | **Every run is made again on the owner's MacBook**, so all runtimes come from one machine under the same conditions (§7). This replaces the earlier plan for the group to run on its own devices. |
| D3 | 6.7 Test 7b (number of servers) uses the 6- and 10-server normal-day Base runs, and states their job counts (257 and 414). |
| D4 | If 6.7 Test 7d (shorter days) is run, it keeps only the workloads whose arrival and deadline both fall inside the shorter day, unchanged, and reports how many remain. |
| D5 | The site shows electricity and water: the amount used and what it cost, for every run. |

---

## 2. What the model already has

Checked on 2026-11-25 against the 78 per-tick runs of releases 1.5.0 and 1.5.1.

- **Electricity is recorded per run**, for the baseline (least-loaded) and the optimized
  schedule: servers (`E_IT_kWh`), CRAC (`E_crac_kWh`, also per zone), cold-plate pumps
  (`E_cp_kWh`) and the total (`E_total_kWh`). Per period it is in `comparison_period.csv`.
  The site shows the amounts, not the cost.
- **Water: the model uses none up** (checked in the code, the docs and the master document).
  Water appears only as the cold-plate coolant. Its density and heat capacity set how much heat
  a plate can carry, and the optimizer chooses its flow (one of five settings, 0.10–0.30 L/min)
  and inlet temperature (20–39.95 °C) every period. The flow is stored per server and period
  (`server_period.csv`, `cp_flow_Lmin`). The loop is closed: the same water goes round and round.
  The CRAC cools air. **No equation charges electricity for cooling the water** (no chiller or
  cooling tower; flagged in `PROJECT_CONTEXT.md`). The only cold-plate electricity is the pump,
  about 0.04 Wh a day.
- **Zones come from `zone_map`.** Any grouping of servers into zones is a run switch (6.1 Test 1
  uses it). One zone is `zone_map 1,1,1,1,1,1`.
- **Solver effort is recorded per tick** (`ticks.csv`: solve time, wall time, MIP gap, status,
  binaries, constraints) and summed up in `summary.json` `per_tick`. The site shows total solve
  time, the worst tick's gap, ticks at the 60 s cap and the stuck tick.
- **Runs do not record the machine they ran on.** From their Python version, 72 of the 78 runs
  were made on GitHub Actions (Linux, 4 cores, Python 3.12.3) and the six 6.5 Model A and B runs
  on 6 servers on the MacBook (Python 3.14.3). So today's runtimes come from two kinds of machine.

## 3. Electricity and water on the site

For every run, baseline and optimized: how much was used, and what it cost. All of it is
computed from files the runs already store, so it works for every run, old or new, without
solving again.

### 3.1 Electricity

| Figure | How |
|---|---|
| Electricity used, kWh | stored: servers, CRAC, cold-plate pumps, total |
| Electricity cost, ₱ | kWh used × the price, for each part and the total |

**Price: ₱15.2489/kWh**, constant all day: the guide's figure (Meralco, November 2026, General
Service A, over-400-kWh row, per-kWh charges and credits only; no VAT, no fixed monthly
charges). It lives in one place, `ELECTRICITY_PRICE_PHP_PER_KWH` in
`scheduler/experiments.py`, with its source beside it. The site states the price and what it
leaves out wherever a cost appears.

Example, 6 servers, normal day (1.5.0): the baseline uses 50.04 kWh (₱763.04) and the Base
43.15 kWh (₱657.95), ₱105.09 or 13.8 % less.

### 3.2 Water

| Figure | How | 6 servers, normal day (1.5.0) |
|---|---|---|
| Water pumped through the cold plates, L | Σ over plates and periods of flow × 5 min | baseline 864 L, Base 846 L |
| Water used up, L | 0: the loop is closed | 0 |
| Water cost, ₱ | the W1 figure × the water price (W2) | "no price set" until W2 |

The pumped figure is water moved round the loop, not water drawn from the tap. A closed loop is
filled once and tops up only for leaks, so pricing every pumped litre would charge for the same
water about 850 times a day. The site labels the two figures plainly ("pumped round the
cold-plate loop", "used up") and prices the one W1 picks.

### 3.3 Where it shows

| Page | What is added |
|---|---|
| Charts and key results (one run) | Tiles: electricity cost, water pumped, water used up, water cost; baseline against optimized, like the other tiles. A small table: kWh and ₱ for servers, CRAC, pumps and total. |
| Overview (Chapter 6 table and its CSV) | Columns: Electricity cost (₱), Water pumped (L), Water used up (L), Water cost (₱) |
| Section pages 6.1–6.5 | Cost and water join each section's table |

Every figure carries its unit in the column header. A run with no cold plates shows 0 L.

## 4. Runtime figures on every run

Added for every run, next to what the site already shows:

| Figure | Source | Change |
|---|---|---|
| Total run time (wall clock) | sum of `tick_wall_s` | record `total_wall_s` in `per_tick`; older runs: computed from `ticks.csv` |
| Average and longest solve per tick | `ticks.csv`, `slowest_tick_solve_s` | record `mean_tick_solve_s` |
| Ticks that reached the gap, ticks that hit the cap | `n_ticks_optimal`, `n_ticks_time_limit` | none |
| Model size: decisions, yes/no decisions, rules | `n_binaries`, `n_constraints` per tick; `n_variables` for one solve only | record `n_variables` in `ticks.csv`; show tick 1, the full-day window and the largest |
| Machine | new `provenance.machine`: OS, CPU model, cores, memory, Python | recorded from the next run on; older runs show "not recorded" |
| Finished with a valid schedule? | `outcome` (done / stuck at tick n), `checks` | none |

Ticks that run past 60 s are recorded at their real time, as the guide asks.

## 5. 6.1 Test 3: all servers in one cooling zone

**Question:** does one shared CRAC supply-air temperature for all servers change energy,
emissions or workload performance, compared with the two zones of the Base?

| Guide | Model |
|---|---|
| All six servers in one zone | `zone_map 1,1,1,1,1,1` (10 servers: ten 1s) |
| One shared supply temperature per period | follows: the model has one supply temperature per zone and period |
| Same temperature bounds and rules | unchanged: 18–27 °C, ramp limits, thermal cap, cold plates on |
| Waiting workloads may move among all servers | unchanged: `reassignment free` |

New test: `Test("s1_t3_one_zone", "All servers in one cooling zone",
(("zone_map", ONE_ZONE),))`. `ONE_ZONE` is filled from the configuration like `REGROUP`
(`(1,) * n_servers`). It is added to section 6.1 as Test 3, to the batch notebook's `RUNS` and
to the runlist. Runs: 6 and 10 servers × light / normal / heavy = **6 runs**.

**Cooling capacity.** Each zone's CRAC is capped at min(116 kW, the zone's maximum IT power)
(`optimize.py:498`). Two zones allow 232 kW in all, one zone 116 kW. The fleet's maximum IT
power is about 3 kW (6 servers) and 5 kW (10 servers), so the cap never binds either way, and
the test keeps 116 kW per zone (Q5).

**What to measure.** Already in the run outputs: assignments and moves
(`reassignment.csv`, `n_reassigned`, `n_cross_zone`, always 0 with one zone), waiting and
completion times (`schedule.csv`), missed deadlines and unplaced workloads, IT, CRAC and
cold-plate electricity, carbon, server temperatures and headroom, DPF by server
(`server_period.csv`).

**Graphs on the 6.1 page:** CRAC electricity over the day, one zone against the **sum of the
Base's two zones**; average waiting time by workload type (time-sensitive, delay-tolerant);
server temperatures if they differ.

What to expect: the Base usually holds both zones at or near 27 °C, the top of the range. If it
does here too, one zone at 27 °C gives the same cooling and the test shows no change.

## 6. 6.7: model size, solve time and solution quality

**Question:** how does making the model larger affect solve time, and which setups still finish
with a complete valid schedule at the base solver settings (60 s per tick, 0.1 % gap)?

### 6.1 Core: a runtime report from the full re-run

Once every run comes from the MacBook (§7), the runs themselves are a clean set of model sizes.
The core of 6.7 needs **no runs of its own**:

| Guide test | Comparison | Runs it reads |
|---|---|---|
| 7a Workloads | light, normal and heavy day: 91, 257, 370 jobs on 6 servers; 199, 414, 604 on 10 | the 6 Base runs |
| 7b Servers | 6 against 10 servers, normal day | 2 Base runs (D3) |
| 7c Cooling zones | 1 against 2 zones, each fleet and day | Base and 6.1 Test 3 |
| All tests | solve time of every test on each fleet and day, which shows how much it varies with the settings | all 84 |

Recorded for each run: §4's figures. Graphs on a new 6.7 page: total solve time against job
count, server count and zone count; average and longest tick against job count. Markers: every
tick reached the gap / some hit the cap / stuck before the end of the day.

What the core cannot claim, and the thesis states:
- **7a is not one factor at a time.** A heavier day has more jobs and also fills the servers
  more, so the two effects are mixed.
- **No day-length comparison (7d)**, and only 1 and 2 zones (no 3 or 6).
- **One run per setup**, so no median of three. The spread across tests is shown instead.

As of 1.5.x, on GitHub Actions: Base solve time 28, 62 and 104 min on 6 servers (light, normal,
heavy), 52, 78 and 95 min on 10; ticks at the cap 0, 11, 29 and 3, 12, 21. The re-run replaces
these.

### 6.2 Extras: the guide's controlled tests (optional, S1)

If the group wants the guide's version, these come after the core, on the same MacBook, 6
servers, normal day, Base switches:

| Test | Values | Built by |
|---|---|---|
| 7a Workloads, one factor at a time | 50, 100, 150, 200 (+ 257, the reference) | nested seeded samples of the 257: shuffle once with seed 42, take the first n; arrivals, deadlines and sizes unchanged. New scenarios `servers6_w050` … `_w200` |
| 7c Cooling zones | 3 and 6 (+ 1 and 2 from the core) | `zone_map`: server s in zone ((s − 1) mod Z) + 1, which is how the Base alternates (Q9): `1,2,3,1,2,3` and `1,2,3,4,5,6` |
| 7d Day length | 6, 12, 18 h (+ 24 h) | first 72, 144, 216 periods from 06:00, with that part of the carbon curve; only workloads that fit (D4). New scenarios `servers6_h06` … `_h18` |
| Repeats | each setup 3 times | a `repeat` setting (1, 2, 3), ignored when matching a run to its test; run-name suffix `_r2`, `_r3` |

Size: 9 setups. Once each: 9 runs, about 9 h. Three times each, with the reference repeated
too: 30 runs, about 30 h. The fifth guide graph (average solve per tick against day length)
comes only from 7d.

## 7. Re-running every run on the MacBook

### 7.1 Why

So every runtime in 6.7 and on the site comes from one machine under the same conditions, and
the three 10-server runs that crashed HiGHS on the Linux runners (they solve on macOS) are no
longer a gap.

### 7.2 What it means for the results

Each tick stops at 60 s, so a faster machine gets further and can find slightly better
schedules. **Carbon, electricity and the stuck runs can all shift a little, not only the
runtimes.** The re-run is a new release that replaces every published number on the site and
in the thesis tables. The 1.5.x results stay in git history.

### 7.3 The runs

| | |
|---|---|
| Runs | 78 (every test of 6.1–6.5 on 6 and 10 servers, light / normal / heavy) + 6 (6.1 Test 3) = **84**, plus §6.2's extras if S1 says so |
| Time | the 78 took 76 h back to back on GitHub Actions; the longest single run 2 h 14 min. The MacBook is likely faster; the timing run settles it |
| Machine | Apple M4, 10 cores, 16 GB, macOS 26.6 |
| List | `logs/runs/v<release>/runlist.txt`, from `tools/runlist.py` |

Order:
1. **Timing run:** 6 servers, normal day, Base. Compare with its 62 min on Actions and estimate
   the batch.
2. 6 servers: light, normal, heavy.
3. 10 servers: light, normal, heavy.
4. §6.2's extras, if S1 says so.

### 7.4 Conditions, the same for every run

- **One run at a time** (M1). Two at a time halves the total but slows each run and makes the
  timings depend on what else ran.
- **One Python**: the project's environment, `uv run` (Python 3.12.13, highspy 1.15.1) (M2).
  Never the system or Homebrew Python.
- Plugged in, kept awake (`caffeinate -is`), Low Power Mode off, no heavy use while it runs.
- Same settings as the current runs: per tick, 60 s per tick, 300 s for a tick with no schedule,
  0.1 % gap.
- An interrupted run resumes from its checkpoint by running the same command again.
- A run stuck at a tick is kept as a valid result, as in 1.5.x, and marked on the site.
- Each run records `provenance.machine` (§4), so a run from another machine shows.

## 8. On hold: 6.6, electricity cost against carbon

Held on 2026-11-25 (D1). What was found, for when it resumes:

- **The cost of any schedule needs no new run.** With one price all day, cost = kWh × ₱15.2489,
  which §3 shows for every run. That answers the guide's question "what electricity cost goes
  with the carbon-minimizing schedule?": ₱657.95 on the 6-server normal day, ₱105.09 less than
  the baseline (1.5.0).
- **A cost-minimizing run would match the Base.** With one price, minimizing cost means
  minimizing electricity, which the 6.4 flat-carbon runs already do. They land within 0.6 % of
  the Base on every fleet and day, inside the solver's gap.
- **Why:** carbon here is electricity × the hour's grid intensity. About 98 % of the Base's
  carbon saving comes from using less electricity (mostly a warmer CRAC), about 2 % from timing
  work into cleaner hours. Idle power, about 75 % of all electricity, is the same every hour and
  cannot be shifted. The daily carbon shape is synthetic.
- **A real trade-off would need** a price that changes by hour, or a real hourly carbon curve
  with bigger swings.

## 9. Decisions (owner approved the recommendations, 2026-11-25; W2 open)

| # | Question | Options | Recommendation |
|---|---|---|---|
| W1 | Which water figure does the site price? | A. Water pumped round the loop. B. Water used up (0). | B, with the pumped figure shown beside it, unpriced: the loop uses no water up, so its honest cost is ₱0. |
| W2 | Water price and source | A tariff with its source, as the guide gives for Meralco | The group supplies it; until then the column reads "no price set". |
| S1 | 6.7: core only (§6.1), or also the guide's controlled tests (§6.2)? | A. Core only. B. Core + extras once each (9 runs). C. Core + extras with 3 repeats (30 runs). | A for the thesis deadline; B if the group wants day length and 3 / 6 zones. |
| M1 | Runs at once on the MacBook | one, or a fixed two | One. |
| M2 | Python for the re-run | the project's 3.12.13 via `uv run` | Yes. |
| Q5 | Keep 116 kW CRAC capacity per zone with fewer zones? | keep (it never binds), or scale to 232 kW ÷ zones | Keep, and state that it never binds. |
| Q9 | Zone rule for 3 and 6 zones (only if S1 is B or C) | alternate, or group by server type | Alternate: it reproduces the Base at 2 zones. |

## 10. Work and releases

| Release | What | Runs |
|---|---|---|
| **1.6.0** | Electricity and water on the site (§3); runtime figures and `provenance.machine` (§4); 6.1 Test 3 in `experiments.py`, the batch notebook and the runlist (§5); the 6.7 page (§6.1), showing the existing runs until the re-run lands. Existing runs show the new figures at once. | none |
| **1.7.0** | The MacBook re-run (§7): 84 runs replace every result. 6.7 reads them. | 84 (+ extras) |

Notebooks resync with `tools/sync_notebooks.py`.

Tests (only where a rule changes):
- A run's electricity cost is its kWh × the price, and its water pumped is the sum of its
  cold-plate flows over the day, read back through the site's data functions.
- The one-zone test matches its runs, like 6.1 Test 1.
- If S1 is B or C: a workload sample keeps its workloads' arrivals and deadlines and holds every
  smaller sample; a shortened day holds only workloads that fit; a repeat matches the same test
  as its first run.

## 11. Acceptance

- Every run on the site shows electricity used and its cost (per part and total), water pumped,
  water used up and water cost, for the baseline and the optimized schedule. The Chapter 6 CSV
  has the same columns with units.
- Every run shows its total run time, average and longest tick, model size and machine (or
  "not recorded").
- 6.1 shows Test 3 with the CRAC-over-the-day graph against the Base's two zones.
- The 6.7 page shows solve time against job, server and zone count, with outcome markers.
- After 1.7.0, every run on the site names the same machine.
- `uv run pytest` passes.
