# ADR 0006: A round-robin baseline, on a page of its own

**Status:** Accepted, 2026-12-11 (the owner's request of that day, issue #5). Extended the
same day to every fleet and day (P3).
**Source:** the client's "New scenario - round-robin baseline no opti", kept with its reading in
[`docs/specs/2026-12-11-round-robin-baseline/spec.md`](../specs/2026-12-11-round-robin-baseline/spec.md),
and the owner's answer of 2026-12-11: "just have a new section for it on the streamlit".

## 1. Context

- The only reference schedules so far are the heuristic baselines every run writes
  (`least_loaded` by default), and the Base's optimized schedule. The client asks for a second,
  simpler heuristic, servers taking turns, on the 6-server normal day, with the same metrics
  as the other schedules, scheduling runtime and makespan included.
- No schedule records how long a baseline rule takes, and nothing computes makespan.
- A run is matched to a Chapter 6 test by its settings alone. A baseline-only run of
  `least_loaded` has the Base's settings, so it would have replaced the Base on every page.

## 2. Decisions

| # | Decision |
|---|---|
| R1 | **`round_robin` is a baseline rule** beside `least_loaded`, `fastest_first` and `random` (`scheduler/baseline.py`). Workloads in file order (arrival, then index); servers in number order. At each period from the workload's arrival, the search starts at the server after the last one picked and takes the first with room for the whole run; a server without room is skipped and loses its turn. A workload placed nowhere leaves the turn where it was. Like `least_loaded`, it ignores temperature and deadlines and sizes the run at the server's nominal speed. These are the proposed answers of the spec; the client has yet to confirm them. |
| R2 | **Cooling as in the least-loaded baseline:** CRAC supply air at 18 °C, cold plates on at 0.30 L/min and 20 °C (the `RunSettings` defaults). |
| R3 | **Scheduling runtime is the time to build the schedule**, without the evaluation: `baseline.build_time_s` in every run's `summary.json` from this release. For the Base it is the solver's time over every tick. |
| R4 | **Makespan is the last completion, from the start of the day**, computed by the site from `schedule.csv`; it is shown on the new page only. |
| P1 | **The round-robin baseline has its own page** ("Round-robin baseline", under Chapter 6 in the sidebar), not a place in one of 6.1 to 6.7: it is a reference schedule, not a test of a section. It compares the round-robin baseline, the least-loaded baseline and the Base's optimized schedule. |
| P2 | **Both baselines on that page come from baseline-only runs** of their rule (`results/<configuration>/baseline_round_robin`, `baseline_least_loaded`), so both have a recorded runtime. The least-loaded run gives the same schedule and figures as the Base run's own baseline (checked on every configuration). A run with no solve (`solver` null in `summary.json`) stands for no test. |
| P3 | **Every fleet and day has both runs**: 2, 6 and 10 servers on the light, normal and heavy day, 18 runs (the owner, 2026-12-11: "can we do this for all server types? 2/6/10 on low normal high?"). The client asked only for 6 servers, normal day; the page opens on whichever configuration is picked. |

## 3. Consequences

- The Base runs made before 1.10.0 record no baseline runtime; the page reads the least-loaded
  runtime from its own run.
- On the 6-server normal day makespan is 24 h for every schedule: a workload arriving at 20:00
  runs 10 hours, to the end of the day. It cannot tell these schedules apart on this day.
- On every fleet and day the round-robin baseline places every workload on arrival, with no
  missed deadline, and lands within 0.5 % of the least-loaded baseline's carbon (2 to 10
  servers, light to heavy day).
