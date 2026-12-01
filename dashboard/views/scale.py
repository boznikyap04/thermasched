"""Section 6.7: how model size affects solve time, read from the runs on the site. Solve time
against the number of workloads (jobs), servers and cooling zones, with each run marked by how
it ended. It needs no runs of its own (docs/PRD_CH6_COST_ZONES_SCALE.md §6.1)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard import charts, data, state
from scheduler import experiments as ex

TITLE = "Model size, solve time and solution quality"
SHORT_TITLE = "Model size"
ICON = ":material/speed:"
BASE = ex.TEST_BY_ID["base"].name
ONE_ZONE = "s1_t3_one_zone"
SOLVE = "Solve time, all ticks (min)"
CANNOT = (
    "**What these runs cannot claim.** The workload comparison (7a) is not one factor at a "
    "time: a heavier day has more workloads and also fills the servers more, so the two "
    "effects are mixed. There is no day-length comparison (7d), and only one and two cooling "
    "zones (no three or six). Each setup has one run, so there is no median of three; the "
    "spread across the tests of a configuration is shown instead.")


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
        "in all, so a few ticks take well over 60 s. These charts read the runs on the site, so they need no runs of their own. "
        f"**{len(runs)} runs.** Machines: {_machines(runs)}. Runtimes compare fairly only "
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
        st.caption("The normal-day Base on each fleet. The larger fleet's day also has more "
                   "workloads, since a day's workloads fill a share of the fleet.")

    st.subheader("Cooling zones (7c)")
    zones = runs[runs["test_id"].isin(["base", ONE_ZONE])]
    zones = zones.assign(group=zones["zones"].map(
        lambda z: "–" if pd.isna(z) else f"{int(z)} zone" + ("s" if z != 1 else "")))
    one = zones[zones["test_id"] == ONE_ZONE]
    state.chart(charts.outcome_points(zones, "configuration", "solve_min", "group", pal,
                                      x_title="Configuration", y_title=SOLVE),
                key="scale-zones")
    st.caption("The Base (two zones) against 6.1 Test 3 (every server in one zone) on each "
               "fleet and day."
               + ("" if not one.empty else " 6.1 Test 3 has no run yet, so only the Base "
                  "shows."))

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
