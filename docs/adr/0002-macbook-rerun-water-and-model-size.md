# ADR 0002: Every run again on the MacBook; water and electricity cost on the site; 6.7 from the runs

**Status:** Accepted, 2026-11-25 (the owner approved the recommendations of
[`docs/PRD_CH6_COST_ZONES_SCALE.md`](../PRD_CH6_COST_ZONES_SCALE.md) §9; W2 stays open).
**Source:** the thesis group's guide of 2026-11-23
([`references/thesisb_11-23.pdf`](../references/thesisb_11-23.pdf), kept locally) and the
owner's requests of 2026-11-25. The work is in the PRD; this records what was decided.
**Superseded in part:** S1 for 6.7 Tests 7c and 7d, by
[ADR 0004](0004-model-size-zones-horizon-and-two-servers.md) (2026-12-04).

## 1. Context

- Today's runtimes come from two kinds of machine: 72 of the 78 runs of 1.5.x were solved on
  GitHub Actions (Linux, 4 cores, Python 3.12.3), the six 6.5 runs on 6 servers on the
  owner's MacBook (Python 3.14.3). Runs did not record the machine. Each tick stops at 60 s,
  so a faster machine gets further: carbon, electricity and the stuck runs can shift, not
  only the runtimes.
- The guide asks for 6.7 (model size against solve time), for the cost of electricity, for
  water, and for 6.1 Test 3 (all servers in one cooling zone).
- The model uses no water up. Water is only the cold-plate coolant, in a closed loop: the
  optimizer picks its flow (0.10–0.30 L/min) and inlet temperature each period, and the
  same water goes round. No equation charges electricity for cooling the water.

## 2. Decisions

| # | Decision |
|---|---|
| D1 | **6.6 (electricity cost against carbon) is on hold.** With one price all day, cost is kWh × price, which the site shows for every run; a cost-minimizing run would match the 6.4 flat-carbon runs. |
| D2 | **Every run is made again on the owner's MacBook** (Apple M4, 10 cores, 16 GB, macOS 26.6), so every runtime comes from one machine under the same conditions. Release 1.7.0; 84 runs: every test of 6.1–6.4 on 6 and 10 servers and 6.5 on 6 servers (light, normal, heavy), as in 1.5.x, plus 6.1 Test 3 on both fleets (6). The 1.5.x results stay in git history. |
| M1 | **One run at a time.** Two at a time would halve the total but make each timing depend on what else ran. |
| M2 | **One Python:** the project's environment via `uv run` (Python 3.12.13, highspy 1.15.1), never the system or Homebrew Python. Plugged in, kept awake (`caffeinate -is`), Low Power Mode off. Same solver settings as 1.5.x: per tick, 60 s per tick, 300 s for a tick with no schedule, 0.1 % gap. `tools/macbook_rerun.py` runs the list under these conditions and resumes where it stopped. |
| — | **Every run records its machine** (`provenance.machine`: OS, CPU model, cores, memory, Python), its wall clock (`per_tick.total_wall_s`), its average solve per tick (`per_tick.mean_tick_solve_s`) and each tick's variables (`ticks.csv` `n_variables`), from release 1.6.0 on. Older runs show the machine as "not recorded". |
| D5 | **The site shows electricity and water for every run**, baseline and optimized, computed from the stored results (no re-solve). Electricity cost = kWh × ₱15.2489/kWh, constant all day (Meralco, November 2026, General Service A, over-400-kWh row, per-kWh charges and credits only; no VAT, no fixed monthly charges), held in `scheduler/experiments.py` `ELECTRICITY_PRICE_PHP_PER_KWH`. |
| W1 | **The priced water figure is the water used up, 0 L**: the loop is closed, so its honest cost is ₱0. The water pumped round the loop (Σ flow × 5 min over plates and periods, about 850 L a day on 6 servers) is shown beside it, unpriced: pricing it would charge for the same water about 850 times a day. |
| W2 | **Open.** No water price is set: the group supplies a tariff with its source. Until then the water-cost column reads "no price set" (`WATER_PRICE_PHP_PER_L = None`). |
| Q5 | **6.1 Test 3 keeps 116 kW CRAC capacity per zone.** One zone allows 116 kW, two 232 kW; the fleets draw about 3 kW (6 servers) and 5 kW (10) of IT, so the cap never binds either way. |
| S1 | **6.7 is the core only**: solve time against workloads (the Base on the light, normal and heavy day), servers (6 against 10, normal-day Base) and cooling zones (the Base against 6.1 Test 3), and the solve time of every test, read from the runs. No runs of its own, no controlled workload samples, day lengths, 3 or 6 zones, or repeats. |

## 3. Consequences

- **1.7.0 replaces every published number** on the site and in the thesis tables, not only
  the runtimes. Until it lands, 6.7 reads the 1.5.x runs, whose runtimes come from two kinds
  of machine; the page lists the machines.
- 6.7 cannot claim: one factor at a time for workloads (a heavier day has more workloads and
  fills the servers more), a day-length effect (7d), 3 or 6 zones, or a median of repeats.
  The thesis states these.
- The 10-server fleet still has no 6.5 runs; adding them later is six more lines in
  `logs/runs/v1.7.0/runlist.txt`.
- When the group gives a water price, setting `WATER_PRICE_PHP_PER_L` prices the water used
  up, which stays ₱0 while the loop is closed.
