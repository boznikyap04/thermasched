# ADR 0003: The site drops the 2-server fleet

**Status:** Proposed, 2026-12-01 (issue #1; the owner approves on merge). The thesis text is
open (Q1).
**Source:** the owner's request in issue #1: "I don't actually think we need to display the
2 server configs on the site anymore since they aren't being displayed anywhere anyway."

## 1. Context

- Release 1.5.0 added three fleets to `scheduler/experiments.py`: 10 servers, 6 servers and
  2 servers (two mid servers: `servers2`, `servers2_light`, `servers2_heavy`). The 2-server
  fleet was never run: it is in no batch (`docs/PLAN.md`), its scenarios are not in
  `scenarios/`, and the site has shown it only as *not run in this release*.
- The solver, the batch notebook and the site share one list of configurations; the
  notebooks carry a copy of `scheduler/` and `dashboard/`.

## 2. Decisions

| # | Decision |
|---|---|
| D1 | **The site shows two fleets, 10 and 6 servers.** `FLEETS` and `CONFIGURATIONS` in `dashboard/data.py` hold them; the picker, the Chapter 6 *Overview*, the section pages, 6.7 and the run picker read them. A `?config=servers2` link opens on the first fleet with runs. |
| D2 | **`scheduler/experiments.py` keeps the 2-server fleet.** The model, the scenarios and the notebooks are unchanged, so no run is made again. A run solved on a `servers2*` scenario still opens under *Output files*, among the runs of no configuration. |
| Q1 | **Open.** Whether the thesis text that mentions a 2-server fleet changes too. |

## 3. Consequences

- The Chapter 6 *Overview* no longer lists 2 servers as not run, and its run count covers
  the two fleets only.
- No configuration on the site lacks a cold plate, so 6.2 applies to every one.
- Bringing the 2-server fleet back on the site means adding `servers2` to `FLEETS` in
  `dashboard/data.py`, once it has runs.
