"""Section 6.7: how model size affects solve time. Solve time against the number of workloads
(jobs, 7a) and servers (7b), read from the runs of 6.1 to 6.5; against the number of cooling
zones (7c) and the length of the day (7d), from the six-server normal day with one factor
changed, each setup solved three times (scheduler/experiments.py SCALE_SERIES); and the solve
time of every test. Each run is marked by how it ended."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard import charts, data, state
from scheduler import experiments as ex

TITLE = "Model size, solve time and solution quality"
SHORT_TITLE = "Model size"
ICON = ":material/speed:"
BASE = ex.TEST_BY_ID["base"].name
SOLVE = "Solve time, all ticks (min)"
CANNOT = (
    "**What these runs cannot claim.** The workload comparison (7a) is not one factor at a "
    "time: a heavier day has more workloads and also fills the servers more, so the two "
    "effects are mixed; the same holds for the server comparison (7b), since a larger fleet's "
    "day has more workloads. 7a and 7b have one run per setup. The cooling-zone (7c) and "
    "day-length (7d) comparisons change one factor on the six-server normal day and solve "
    "each setup three times. A shorter day (7d) also holds fewer workloads: only those that "
    "arrive in it and can still finish by its end.")
SERIES = {sr.key: sr for sr in ex.SCALE_SERIES}
RECORD = {   # 6.7's "What to record", per solve: column -> header
    "x": "Setup", "repeat": "Solve", "n_workloads": "Workloads (jobs)",
    "n_zones": "Cooling zones", "periods": "Periods", "n_variables": "Variables (largest tick)",
    "n_binaries": "Binary variables (largest tick)",
    "n_constraints": "Constraints (largest tick)", "solve_min": SOLVE,
    "wall_min": "Run time, wall clock (min)", "mean_tick_s": "Average solve per tick (s)",
    "longest_tick_s": "Longest solve per tick (s)", "n_ticks": "Ticks re-planned",
    "n_ticks_optimal": "Ticks that reached the 0.1 % gap",
    "n_ticks_at_cap": "Ticks at the 60 s cap", "mip_gap": "Largest gap left (worst tick)",
    "outcome": "Outcome", "stuck_reason": "Why it got stuck", "n_late": "Missed deadlines",
    "n_unplaced": "Unplaced workloads", "machine": "Machine",
}


def _fleet_label(n: int) -> str:
    return f"{n} servers"


def _machines(frame: pd.DataFrame) -> str:
    counts = frame["machine"].value_counts()
    return "; ".join(f"{m} ({n} {'run' if n == 1 else 'runs'})" for m, n in counts.items())


def _jobs(frame: pd.DataFrame) -> str:
    """'91, 257, 370 jobs on 6 servers; 199, 414, 604 on 10'."""
    parts = []
    for n, d in frame.groupby("servers", sort=False):
        parts.append(", ".join(f"{int(j)}" for j in d.sort_values("jobs")["jobs"])
                     + (f" jobs on {n} servers" if not parts else f" on {n}"))
    return "; ".join(parts)


def _series(frame: pd.DataFrame, key: str, pal, caption: str, per_tick: bool = False) -> None:
    """One 6.7 comparison with repeats (7c or 7d): total solve time against the setup (and,
    for 7d, the average solve per tick), median and range of the solves, and every solve's
    figures in a table."""
    sr = SERIES[key]
    st.subheader(f"{sr.title} ({key})")
    d = frame[frame["series"] == key] if not frame.empty else frame
    want = len(sr.points) * ex.SCALE_REPEATS
    if d.empty:
        st.info(f"No run yet: {want} solves to make ({len(sr.points)} setups, "
                f"{ex.SCALE_REPEATS} each).")
        return
    d = d.assign(test=d["test_id"].map(lambda t: ex.TEST_BY_ID[t].name))
    state.chart(charts.repeat_points(d, "x", "solve_min", pal, x_title=sr.x_title,
                                     y_title=SOLVE), key=f"scale-{key}")
    if per_tick:
        state.chart(charts.repeat_points(d, "x", "mean_tick_s", pal, x_title=sr.x_title,
                                         y_title="Average solve per tick (s)"),
                    key=f"scale-{key}-tick")
        st.caption("The average solve per tick against the length of the day shows whether a "
                   "longer day only needs more ticks or also makes each tick harder.")
    st.caption(caption + f" **{len(d)} of {want} solves on the site.** The line joins the "
               "median of each setup's solves; the bar spans the shortest to the longest.")
    shown = d.assign(outcome=d["outcome"].map(data.OUTCOMES))[list(RECORD)]
    st.dataframe(shown, hide_index=True, column_config={
        k: st.column_config.NumberColumn(h, format="%.1f" if k.endswith(("_min", "_s"))
                                         else "percent" if k == "mip_gap" else "%d")
        if k not in ("outcome", "stuck_reason", "machine")
        else st.column_config.TextColumn(h) for k, h in RECORD.items()
    } | {"x": st.column_config.NumberColumn(sr.x_title, format="%d", pinned=True)})
    st.download_button("Download (CSV)",
                       shown.rename(columns=RECORD | {"x": sr.x_title}).to_csv(index=False)
                       .encode("utf-8-sig"),
                       file_name=f"chapter6_6.7_{key}.csv", mime="text/csv",
                       icon=":material/download:", key=f"dl-scale-{key}")


def render() -> None:
    st.title(f"6.7 {TITLE}")
    st.markdown("*How does making the model larger affect solve time, and which setups still "
                "finish with a complete valid schedule at the base solver settings?*")
    table, _ = state.chapter6()
    runs = data.model_size_frame(table)
    if runs.empty:
        st.info("No run on the site yet.")
        return
    runs["fleet"] = runs["servers"].map(_fleet_label)
    st.caption(
        "Every run re-plans at each 5-minute period, to a 0.1 % gap. Each tick's solve stops "
        "at 60 s (the solver may overrun by a few seconds) with the best schedule found by "
        "then; a tick that has found no schedule at all by 60 s is solved again, up to 300 s "
        "in all, so a few ticks take well over 60 s. 7a, 7b and the last chart read the runs of "
        "6.1 to 6.5; 7c and 7d have runs of their own. "
        f"**{len(runs)} runs of 6.1 to 6.5.** Machines: {_machines(runs)}. Runtimes compare fairly only "
        "between runs made on the same machine. Markers: circle, every tick reached the gap; "
        "diamond, some ticks stopped at the 60 s cap; cross, stuck before the end of the day "
        "(its times stop at the stuck tick).")
    pal = state.pal()
    base = runs[runs["test_id"] == "base"]

    st.subheader("Workloads (7a)")
    if base.empty:
        st.info("No Base run yet.")
    else:
        state.chart(charts.outcome_points(base, "jobs", "solve_min", "fleet", pal, lines=True,
                                          x_title="Workloads in the day (jobs)",
                                          y_title=SOLVE), key="scale-jobs")
        st.caption(f"The Base on the light, normal and heavy day: {_jobs(base)}. A heavier "
                   "day has more workloads and also fills the servers more, so this is not "
                   "one factor at a time.")

    st.subheader("Servers (7b)")
    normal = base[base["level"] == ex.LEVEL_BY_KEY[ex.NORMAL].label]
    if normal.empty:
        st.info("No normal-day Base run yet.")
    else:
        normal = normal.assign(x=normal["fleet"] + " (" + normal["jobs"].astype(int).astype(str)
                               + " jobs)", group="Base, normal day")
        state.chart(charts.outcome_points(normal.sort_values("servers"), "x", "solve_min",
                                          "group", pal, x_title="Servers", y_title=SOLVE),
                    key="scale-servers")
        st.caption("The normal-day Base on each fleet (2, 6 and 10 servers). The larger "
                   "fleet's day also has more workloads, since a day's workloads fill a share "
                   "of the fleet.")

    repeats = state.scale()
    _series(repeats, "7c", pal,
            "Six servers, normal day, three solves of each setup. One zone is 6.1 Test 3, two "
            "zones (servers 1, 3, 5 and 2, 4, 6) the Base; three zones put servers 1-2, 3-4 "
            "and 5-6 together, six give each server its own. Each zone's CRAC keeps its "
            "116 kW cap, which the fleet's 3 kW never comes near, so the cap plays no part.")
    _series(repeats, "7d", pal,
            "Six servers, normal day, three solves of each setup: the day cut to its first 6, "
            "12 or 18 hours from 06:00, in the same 5-minute periods; 24 hours is the Base. A "
            "workload stays if it arrives in the shorter day and can still finish by its end "
            "with a period to spare, its deadline moved to the day's end when it fell later; "
            "the others are left out, so a shorter day also has fewer workloads.",
            per_tick=True)

    st.subheader("Average and longest tick")
    if not base.empty:
        ticks = pd.concat([
            base.assign(stat=base["fleet"] + ", average", y=base["mean_tick_s"], dash="solid"),
            base.assign(stat=base["fleet"] + ", longest", y=base["longest_tick_s"],
                        dash="dash")], ignore_index=True)
        state.chart(charts.outcome_points(ticks, "jobs", "y", "stat", pal, lines=True,
                                          dash="dash", x_title="Workloads in the day (jobs)",
                                          y_title="Solve time per tick (s)"),
                    key="scale-ticks")
        st.caption("The Base's average and longest solve per tick. A tick stops at the 60 s "
                   "cap with the best schedule found by then, sometimes a few seconds late. A "
                   "tick with no schedule at 60 s is solved again, up to 300 s in all, which "
                   "is why a longest tick can be well over 60 s.")

    st.subheader("Every test")
    order = [c.label for c in ex.CONFIGURATIONS]
    every = runs.sort_values("configuration", key=lambda c: c.map(order.index), kind="stable")
    state.chart(charts.outcome_points(every, "configuration", "solve_min", "fleet", pal,
                                      x_title="Configuration", y_title=SOLVE, height=380),
                key="scale-every")
    st.caption("The solve time of every test on each fleet and day, which shows how much it "
               "varies with the settings. Hover a marker for its test.")

    shown = every.assign(outcome=every["outcome"].map(data.OUTCOMES))[[
        "configuration", "test", "jobs", "zones", "solve_min", "wall_min", "mean_tick_s",
        "longest_tick_s", "outcome", "machine"]]
    headers = {"configuration": "Configuration", "test": "Test", "jobs": "Workloads (jobs)",
               "zones": "Cooling zones", "solve_min": SOLVE,
               "wall_min": "Run time, wall clock (min)",
               "mean_tick_s": "Average solve per tick (s)",
               "longest_tick_s": "Longest solve per tick (s)", "outcome": "Outcome",
               "machine": "Machine"}
    st.dataframe(shown, hide_index=True, column_config={
        k: (st.column_config.NumberColumn(h, format="%.1f" if k.endswith(("_min", "_s"))
                                          else "%d")
            if k in ("jobs", "zones", "solve_min", "wall_min", "mean_tick_s", "longest_tick_s")
            else st.column_config.TextColumn(h, pinned=k == "configuration"))
        for k, h in headers.items()})
    st.download_button("Download (CSV)",
                       shown.rename(columns=headers).to_csv(index=False).encode("utf-8-sig"),
                       file_name="chapter6_6.7_model_size.csv", mime="text/csv",
                       icon=":material/download:", key="dl-scale")
    st.info(CANNOT, icon=":material/info:")
