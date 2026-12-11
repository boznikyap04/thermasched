---
title: Round-robin baseline (no optimisation)
client: IE Regala thesis group
agreed_with:
status: agreed
revision: 3
recorded: 2026-12-11
updated: 2026-12-11
base_commit: 7b3087f
completed:
---

# Round-robin baseline (no optimisation)

A new heuristic schedule that hands workloads to servers in turns, run on the same day as the
Base run so it can be compared with the least-loaded baseline and the optimised runs. Nothing is
optimised: placement, timing and cooling are all fixed by the rule below.

## Agreement

- **A1.** A new baseline rule, round-robin, sits beside the existing ones (least-loaded,
  fastest-first, random in `scheduler/baseline.py`) and produces a schedule without the solver.
- **A2.** Workloads are taken in arrival order. Workloads that arrive in the same period keep
  their workload order (lowest index first). **(assumed, confirm)**
- **A3.** Servers take turns in number order, 1 – 2 – 3 – 4 – 5 – 6, then back to 1.
- **A4.** For each workload, the search starts at the next server in the rotation and takes the
  first one with enough free cores, enough free memory, and availability for every period of the
  workload's run, starting at its arrival period. Servers that can't take it are skipped.
- **A5.** If no server can take the workload at its arrival period, the rule finds the earliest
  later period at which some server can, and places it there. At that period the server is again
  the first one that fits, counting from the next server in the rotation. **(assumed, confirm)**
- **A6.** After a placement the rotation continues from the server after the one selected (not
  after the one whose turn it was). Skipped servers don't keep their turn.
- **A7.** A workload stays on its assigned server for its whole run once it starts (no
  migration).
- **A8.** A workload that fits nowhere before the end of the day is reported as unplaced, and the
  rotation does not move. **(assumed, confirm)**
- **A9.** Like the least-loaded baseline, the rule checks only cores, memory and availability: it
  ignores temperature and deadlines, and sizes each run at the server's nominal speed. The
  evaluator then applies the real temperatures and DPF. **(assumed, confirm)**
- **A10.** Cooling is held at the same fixed settings as the least-loaded baseline: CRAC supply
  air at 18 °C, and cold plates (where the run has them) at 0.30 L/min and 20 °C
  (`PRD_CH6_RESULTS.md` §1.3).
- **A11.** It is run on 6 servers, normal day (`scenarios/servers6`), with the same 257
  workloads as the Base run, and, from r3, on every fleet (2, 6, 10 servers) and day (light,
  normal, heavy) with that day's Base workloads. Workloads, server specifications, initial
  temperatures, carbon profile and the evaluator are unchanged.
- **A12.** The run reports the same metrics as the other schedules: carbon, electricity by
  component, emissions, electricity cost, the workload schedule, waiting and completion times,
  makespan, temperatures, DPF, missed deadlines, unplaced workloads, and scheduling runtime.
- **A13.** Scheduling runtime is the wall-clock time taken to build the round-robin schedule.
  Baseline schedules don't record a runtime today, so this is new. **(assumed, confirm)**
- **A14.** The Streamlit site gets a new page of its own for the round-robin baseline, in the
  Chapter 6 group of the sidebar. It shows every metric of A12 for the round-robin schedule
  beside the least-loaded baseline and the Base run of the same day, and the round-robin
  schedule as a Gantt chart with its per-server temperatures and DPF. The comparison columns
  and the charts are **(assumed, confirm)**.
- **A15.** Makespan is computed for the three schedules on that page. Nothing in the project
  computes it today. **(assumed, confirm the definition)**

**Out of scope:** a Chapter 6 section number for this run (it has its own Streamlit page
instead, D2); the swing days,
optimising cooling for the round-robin schedule, and any change to the solver or the evaluator.

## Decisions

- **D1** (r1, 2026-12-11): "Base Case" in the source is the 6-server, normal-day Base run.
  Why: that is the run with 257 workloads (`PRD_CH6_COST_ZONES_SCALE.md` D3). Decided by:
  reading of the source.

- **D2** (r2, 2026-12-11): The round-robin baseline gets a new section (page) of its own on
  the Streamlit site, not a place in one of the 6.1–6.7 sections. Why: it is a second
  reference schedule, not a test of any section. Decided by: project owner.
- **D3** (r2, 2026-12-11): Built with the proposed answers below until the client says
  otherwise; the least-loaded column comes from a baseline-only run of its own so its runtime
  is recorded. Why: issue #5. Decided by: project owner. Details:
  [ADR 0006](../../adr/0006-round-robin-baseline.md).

- **D4** (r3, 2026-12-11): The round-robin baseline runs on every fleet and day, not only 6
  servers, normal day. Why: the owner asked for it. Decided by: project owner.

## Open questions

Proposed answers are from the 6-server normal-day Base run (`results/servers6/base`); each
still needs the client's yes.

- A2: for workloads that arrive in the same period, is workload order the right tie-break?
  *Proposed: yes.* 71 periods have 2–7 arrivals; `workloads.csv` is already in arrival, then
  index order, and the least-loaded baseline takes it in that order.
- A5: when no server fits at arrival, should the later start be the earliest period on any
  server (as written), or the earliest period on the next server in turn? *Proposed: as
  written*, the same forward search as the least-loaded baseline. It is unlikely to be needed
  on this day: the least-loaded baseline had no waits, and at peak 206 of 416 cores are busy
  (39 of 64 on the busiest server).
- A8: should an unplaced workload leave the rotation where it was? *Proposed: yes*; none is
  expected on this day.
- A9: should the round-robin rule stay blind to temperature and deadlines, like the
  least-loaded baseline? *Proposed: yes.* The least-loaded baseline peaked at 66.3 °C (below the
  75 °C slowdown onset), DPF 1.0; the evaluator shows whether round-robin does worse.
- A10: should the cold plates be on or off for this run? *Proposed: on*, at 0.30 L/min and
  20 °C on servers 5 and 6, CRAC at 18 °C: the settings of the Base run's least-loaded
  baseline.
- A13: is scheduling runtime the time to build the schedule only, or including evaluation?
  *Proposed: build only*, like the solver time of the optimized runs. Should the least-loaded
  baseline be timed too, for a fair comparison?
- A15: what is makespan here: the last workload's finish time, or the last finish minus the
  first arrival? *Built: from the start of the day.* Either way it is the same for every
  schedule on this day (24 h from the start): a workload arriving at 20:00 runs 10 hours, to
  the end of the day. Is makespan still wanted, or is the longest completion time the
  measure they mean?
- A12: "carbon" and "emissions" are listed separately. Is one the carbon intensity of the
  grid per period and the other the kg CO₂ of the schedule?

## Sources

### r1 · 2026-12-11 · spec from the client, screenshot of a document pasted in the thread

```text
New scenario - round-robin baseline no opti

• Consider workloads in arrival order
• Test the six-server, normal-day setup with the same 257 workloads as the Base Case.
• assign to servers in turns: 1 - 2 - 3 - 4 - 5 - 6 - repeat
• Starting from the next server in the rotation, select the first one with sufficient CPU,
  memory and availability thru the job's execution (Skip servers that cant accommodate it)
• If no server can accommodate the job immediately, find its earliest feasible start time.
  Continue the rotation after the selected server.
• Keep each workload on its assigned server once execution starts.
• Use the same fixed cooling settings as the existing least-loaded/pre-test baseline
• Keep the workloads, server specifications, initial temperatures, carbon profile, and
  evaluation methods unchanged
• Compute the same metrics as the other schedules: carbon, electricity by component,
  emissions, electricity cost, workload schedule, waiting and completion times, makespan,
  temperatures, DPF, missed deadlines, unplaced workloads, and scheduling runtime
```

![The client's round-robin baseline spec](assets/r1-01-round-robin-spec.png)

### r2 · 2026-12-11 · project owner, in the thread

```text
just have a new section for it on the streamlit
```

### r3 · 2026-12-11 · project owner, in the thread

```text
can we do this for all server types? 2/6/10 on low normal high? how long would that take
```

```text
okay do just that
```

## Revision log

| Rev | Date | What changed | Items |
|---|---|---|---|
| r1 | 2026-12-11 | Recorded | A1–A13 |
| r2 | 2026-12-11 | Own Streamlit page instead of a Chapter 6 section (D2); makespan added (nothing computes it yet); proposed answers to the open questions | A14, A15 added |
| r3 | 2026-12-11 | Every fleet and day, not only 6 servers, normal day (D4) | A11 |
