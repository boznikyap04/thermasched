"""The round-robin baseline (docs/specs/2026-12-11-round-robin-baseline/spec.md): its figures
beside the least-loaded baseline and the Base's optimized schedule, its schedule as a Gantt
chart, and its per-server temperatures and DPF. Reads the baseline-only runs of each rule
(data.baseline_runs) and the Base's run."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard import charts, data, state
from dashboard.views.chapter6 import fmt_value

TITLE = "Round-robin baseline"
SHORT_TITLE = "Round-robin baseline"
ICON = ":material/autorenew:"
RULE = (
    "Workloads are taken in arrival order and given to the servers in turns: 1, 2, 3, ..., "
    "then back to 1. Each goes to the first server, counting from the next in turn, with "
    "enough free cores and memory and available for its whole run; servers without room are "
    "skipped. If none has room when it arrives, it starts at the earliest period one has, and "
    "the turn passes to the server after the one it got. A workload stays on its server once "
    "it starts. Nothing is optimized: like the least-loaded baseline, the rule ignores "
    "temperature and deadlines, and the cooling stays fixed (CRAC supply air at 18 °C, cold "
    "plates at 0.30 L/min and 20 °C).")
FORMATS = {"makespan_h": "%.2f"}
RUN_ROWS = {"run": "Run folder", "release": "Release"}


def _value(key: str, v) -> str:
    if key == "runtime_s" and v is not None and pd.notna(v):
        return f"{v:.4f}" if v < 1 else f"{v:,.0f}"
    if key in FORMATS and v is not None and pd.notna(v):
        return FORMATS[key] % float(v)
    return fmt_value(key, v)


def comparison(frame: pd.DataFrame) -> pd.DataFrame:
    """Measures down, schedules across, as display text."""
    rows = {**data.ROUND_ROBIN_MEASURES, **RUN_ROWS}
    out = {"Measure": list(rows.values())}
    for _, r in frame.iterrows():
        out[data.ROUND_ROBIN_SCHEDULES[r["schedule"]]] = [_value(k, r[k]) for k in rows]
    return pd.DataFrame(out)


def _table(frame: pd.DataFrame) -> None:
    st.subheader("Against the least-loaded baseline and the Base")
    st.dataframe(comparison(frame), hide_index=True)
    missing = [label for key, label in data.ROUND_ROBIN_SCHEDULES.items()
               if key not in set(frame["schedule"])]
    st.caption(
        "Same workloads, servers, starting temperatures, carbon profile and evaluation in every "
        "column. Scheduling runtime is the time a baseline rule took to build its schedule, "
        "without the evaluation; for the Base it is the solver's time over every tick. "
        "Makespan runs from the start of the day to the last workload's completion."
        + (f" Not on the site yet: {', '.join(missing)}." if missing else ""))
    st.download_button("Download the comparison (CSV)",
                       frame.rename(columns={"schedule": "Schedule", **RUN_ROWS,
                                             **data.ROUND_ROBIN_MEASURES})
                       .replace({"Schedule": data.ROUND_ROBIN_SCHEDULES})
                       .to_csv(index=False).encode("utf-8-sig"),
                       file_name="round_robin_baseline.csv", mime="text/csv",
                       icon=":material/download:", key="dl-round-robin")


def _gantt(run: data.Run) -> None:
    st.subheader("Round-robin schedule")
    sch = run.schedule[run.schedule["variant"] == "baseline"].copy()
    sch["lane"] = data.gantt_lanes(sch)
    sch["y"], blocks = charts.gantt_layout(run, sch)
    bound = data.period_bounds(run.clock, run.dt_seconds)
    x0, x1 = bound([sch["start"].min(), sch["finish"].max()])
    x_range = [x0 - pd.Timedelta(minutes=10), x1 + pd.Timedelta(minutes=10)]
    st.caption("Each bar runs from the workload's start to its completion on its server; "
               "workloads running at once on a server get their own row. Hover a bar for its "
               "arrival, start, completion, deadline and wait.")
    state.chart(charts.gantt(run, sch, blocks, state.pal(),
                             f"Round-robin · {int(sch['placed'].sum())} workloads placed",
                             show_windows=False, x_range=x_range), key="round-robin-gantt")


def _servers(run: data.Run) -> None:
    st.subheader("Per server")
    stats = data.server_stats(run, "baseline")
    st.dataframe(stats.rename(columns={"s": "No.", "name": "Server", "zone": "Zone",
                                       "model": "Model", **data.SERVER_STATS}),
                 hide_index=True)
    st.caption(f"No. is the server's place in the turns. DPF is the clock-speed factor: below "
               f"1 a server runs slower because it is above {run.T_dvfs_C:g} °C.")
    fig = charts.temperature_heatmap(run, state.pal(), ["baseline"])
    fig.layout.annotations[0].text = "Round-robin"          # its subplot title, not "baseline"
    state.chart(fig, key="round-robin-heatmap")


def render() -> None:
    st.title(TITLE)
    st.caption(RULE)
    config = state.pick_config("round-robin")
    st.caption(data.fleet_text(config))
    runs, infos = state.discover_runs(), state.run_infos()
    found = data.baseline_runs(runs, config, infos)
    if "round_robin" not in found:
        st.info(f"No round-robin run on {config.label}. It is run on 6 servers, normal day.")
        return
    _table(data.round_robin_frame(runs, config, infos))
    run = state.load_run(found["round_robin"])
    _gantt(run)
    _servers(run)
