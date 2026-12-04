# ADR 0004: 6.7 gets cooling-zone and day-length runs, three solves each; the 2-server fleet is run

**Status:** Accepted, 2026-12-04 (the owner's request of that day). Replaces decision S1 of
[ADR 0002](0002-macbook-rerun-water-and-model-size.md) for Tests 7c and 7d. Runs the 2-server
fleet that the proposed ADR 0003 ([PR #3](https://github.com/boznikyap04/thermasched/pull/3), "Site drops the 2-server
fleet") would take off the site: if this lands, PR #3 is closed rather than merged.
**Source:** the thesis group's guide of 2026-12-04
([`references/thesisb_12-04.pdf`](../references/thesisb_12-04.pdf), kept locally), Scenario
7, and the owner's answers of 2026-12-04: "the 7c and 7d work covered and implemented, as
well as the 2 server runs"; the full 2-server fleet; three solves of each 7c and 7d setup.

## 1. Context

- ADR 0002 S1 kept 6.7 to what the runs of 6.1 to 6.5 already show: one and two cooling
  zones, no day lengths, no repeats.
- The guide of 2026-12-04 now lists the servers of each zone for Test 7c (1, 2, 3 and 6
  zones on six servers) and says of Test 7d (6, 12, 18 and 24 hours, five-minute periods):
  "Using the base case model, just edit the planning horizons". It asks for each setup to
  be run three times, reporting the middle runtime and the range, with the cooling capacity
  kept the same.
- The 2-server fleet (two 2.4 GHz R840s, no cold plate) has been in
  `scheduler/experiments.py` since 1.5.0 but was never built or run.

## 2. Decisions

| # | Decision |
|---|---|
| Z1 | **Test 7c, on the six-server normal day:** 1 zone = 6.1 Test 3; 2 zones = the Base (servers 1, 3, 5 and 2, 4, 6, as the guide lists them); 3 zones = servers 1-2, 3-4, 5-6 (`--zone-map 1,1,2,2,3,3`); 6 zones = one server each (`--zone-map 1,2,3,4,5,6`). |
| Z2 | **Cooling capacity stays 116 kW per zone** (Q5 of ADR 0002), not a fixed total split between the zones. The fleet draws about 3 kW of IT, so no zone's cap ever binds and the capacity plays no part in any 7c run; keeping Q5 lets 6.1 Test 3 stay the 1-zone point. The thesis states this in place of "keep the total cooling capacity the same". |
| H1 | **Test 7d cuts the six-server normal day to its first 6, 12 or 18 hours** from 06:00, in the same 5-minute periods (`--horizon-h`, `RunSettings.horizon_h`); 24 hours is the Base. Carbon intensity is cut to the shorter day. |
| H2 | **The same workloads stay where they fit**, by the rule the builder draws a day with: a workload stays if it arrives in the shorter day and, its deadline moved to the day's end when it fell later, still has at least one period of slack (D − A − ET_base ≥ 1). Nothing else about it changes. 42, 163 and 231 of the 257 workloads stay (6, 12, 18 h); 23, 48 and 37 of them have their deadline moved. So a shorter day also has fewer workloads, which the thesis states. |
| R1 | **Every 7c and 7d setup is solved three times** on the same inputs, one at a time on the MacBook, each recording its repeat (`--repeat`, `RunSettings.repeat`, run folder `<test>_r2`, `_r3`). The repeat never changes the solve and decides no test. The first solve of the Base and of 6.1 Test 3 is their 1.7.0 run; 6.1 to 6.5 keep showing that first solve. The 6.7 page shows the median of the three and the shortest-to-longest range. |
| R2 | 7a and 7b keep one run per setup (the runs of 6.1 to 6.5): the guide's "ALREADY HAVE THIS" for 7b, and the owner asked for repeats of 7c and 7d. |
| T1 | **The 2-server fleet is built and run**: `servers2`, `servers2_light`, `servers2_heavy` and their `_swing` twins, built by the cleaning notebook's rules (31, 14 and 41 workloads), every test of 6.1 to 6.5 that applies: no 6.2 (no cold plate), and one run for 6.1 Tests 1 and 3, whose zone maps are the same on two servers of one tier. 36 runs. 7b then has 2, 6 and 10 servers. |
| M1 | **Release 1.8.0 holds the code; the 55 runs come after**, on the MacBook as in ADR 0002 (M1, M2): `tools/macbook_rerun.py`, list `logs/runs/v1.8.0/runlist.txt`, the 2-server timing run first. |

## 3. Consequences

- 6.7 can now claim a one-factor-at-a-time effect of the cooling zones, and of the day's
  length mixed with its number of workloads (H2), each with a median of three solves.
- Until the runs land, the 6.7 page says how many of the 12 solves of each series are on the
  site, and the site lists the 2-server fleet as not run in this release.
- Runtimes of the 1.8.0 runs compare with the 1.7.0 runs: same machine, same solver
  settings, same model (1.8.0 adds switches only; a run without them solves as before).
- Water (W1, W2 of ADR 0002) is not part of this decision: the guide's water price and
  equation are still open with the owner.
