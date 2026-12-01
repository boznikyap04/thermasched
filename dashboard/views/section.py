"""One page per Chapter 6 scenario (6.1-6.5): the Base next to its tests for the configuration
picked at the top (10, 6 or 2 servers, on a light, normal or heavy day), with what the scenario
measures, per-server figures and moved workloads; or one measure across the server counts on
one load level, or across the load levels of one server count."""

from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

from dashboard import charts, data, state
from dashboard.views.chapter6 import (
    BASE, FORMATS, NOTES, csv_bytes, fmt_value, gap_warning, status_cell, stuck_notice)
from scheduler import experiments as ex

SHORT_TITLES = {"6.1": "Cooling zones", "6.2": "Cooling systems", "6.3": "Thermal headroom",
                "6.4": "Reassignment", "6.5": "Ablation"}
ICONS = {"6.1": ":material/grid_on:", "6.2": ":material/ac_unit:",
         "6.3": ":material/thermostat:", "6.4": ":material/swap_horiz:",
         "6.5": ":material/science:"}
# Why a test does not apply to a configuration, by Test.needs.
NOT_APPLICABLE = {"regroup": "it needs two servers of the same tier to regroup",
                  "cold_plates": "it needs a server with a cold plate "
                                 f"({data.cold_plate_server_text()})"}
# Rows under the measures in the comparison table: key -> label.
RUN_ROWS = {"run": "Run folder", "status": "Solver status",
            "time_limit_s": "Time limit (s; per tick: the cap of each tick)", "release": "Release"}
# Sections that list every workload's original and new server.
MOVES = {"6.1", "6.4"}


def _heading(tag: str, name: str) -> str:
    """'Test 1: Same-type servers ...'; the Base is just 'Base', and where it has a tag of its
    own (6.5's Model C), 'Model C: Base, the full model'."""
    if name != BASE:
        return f"{tag}: {name}"
    return tag if tag == BASE else f"{tag}: {BASE}, the full model"


def reference_text(section: ex.Section) -> str:
    """How the page names its reference: 'the Base', or 'Model C, the Base' in 6.5."""
    return "the Base" if section.reference == BASE else f"{section.reference}, the Base"


def reference_note(section: ex.Section) -> str:
    """For a section whose Base has a tag of its own (6.5's Model C): that it is the Base, not
    a run of its own. Empty for the others."""
    if section.reference == BASE:
        return ""
    others = [s.key for s in ex.SECTIONS if s.reference == BASE]
    tag = section.reference
    return (f"**{tag} is the Base.** {tag} is the full model: the same run as the Base of "
            f"{others[0]} to {others[-1]}, not a separate run. Every difference and change (%) "
            f"on this page is taken against {tag}.")


def _shown(rows: pd.DataFrame, section: ex.Section) -> pd.DataFrame:
    """The section's rows in the order the page shows them (6.5: Model A, B, then C); the
    index stays that of the table, where row 0 is the reference."""
    order = {tag: i for i, (tag, _) in enumerate(section.shown)}
    return rows.sort_values("tag", key=lambda tags: tags.map(order), kind="stable")


def _rows(table: pd.DataFrame, config: ex.Configuration, section: str) -> pd.DataFrame:
    rows = table[(table["configuration"] == config.label) & (table["section"] == section)]
    return rows.reset_index(drop=True)


def _comparison(rows: pd.DataFrame, section: ex.Section, changes: bool) -> pd.DataFrame:
    """Measures down, tests across (Base first; in 6.5 Models A, B, then C, the Base), as
    display text. Changes are against the reference, row 0."""
    measures = data.SECTION_MEASURES[section.key]
    pct = data.chapter6_changes(rows) if changes else None
    out = {"Measure": [data.CHAPTER6_COLUMNS[k] for k in measures] + list(RUN_ROWS.values())}
    for i, r in _shown(rows, section).iterrows():
        col = _heading(r["tag"], r["label"])
        ran = data.has_result(rows.iloc[[i]]).iloc[0]
        values = []
        for k in measures:
            text = fmt_value(k, r[k]) if ran else "–"
            if changes and ran and i > 0 and k in data.CHAPTER6_METRICS \
                    and pd.notna(pct.at[i, k]):
                text += f" ({pct.at[i, k]:+.1f} %)"
            values.append(text)
        values += [r["run"] if ran else "–", status_cell(r),
                   (fmt_value("time_limit_s", r["tick_time_limit_s"]
                              if pd.notna(r.get("tick_time_limit_s")) else r["time_limit_s"])
                    if ran else "–"),
                   r["release"] if ran else "–"]
        out[col] = values
    return pd.DataFrame(out)


def _loaded(rows: pd.DataFrame, cat, config: ex.Configuration, section: ex.Section
            ) -> list[tuple[str, data.Run]]:
    """(tag, loaded run) for each test of the section that has a run."""
    out = []
    for tag, tid in section.tests:
        ref, _ = cat[(config.key, tid)]
        if ref is not None and ex.applicable(ex.TEST_BY_ID[tid], config):
            out.append((tag, state.load_run(ref)))
    return out


def _same_schedules(loaded: list[tuple[str, data.Run]], section: ex.Section) -> None:
    """Say which tests have the Base's optimized schedule, so equal figures do not look like a
    mistake. ``loaded`` is in test order, the reference first."""
    if not loaded or loaded[0][0] != section.reference:
        return
    base = loaded[0][1]
    same = [tag for tag, run in loaded[1:] if data.same_schedule(run, base)]
    if not same:
        return
    names = " and ".join([", ".join(same[:-1]), same[-1]] if len(same) > 1 else same)
    st.caption(f"**{names} {'has' if len(same) == 1 else 'have'} the same optimized schedule "
               f"as {reference_text(section)}:** every workload on the same server, starting "
               "in the same period. Their figures differ from the Base's only where the test "
               "changes "
               "cooling, zones or carbon intensity. *Test charts* shows each test against the "
               "Base.")


def _chart(rows: pd.DataFrame, section: str) -> None:
    ran = rows[data.has_result(rows) & ~data.is_stuck(rows)]     # a stuck run has no bars
    if ran.empty:
        return
    tags = ran["tag"].tolist()
    pal = state.pal()

    def col(k):
        return pd.to_numeric(ran[k], errors="coerce").tolist()

    if section == "6.1":
        fig = charts.grouped_bars(tags, {"Zone 1": col("E_crac_zone1_kWh"),
                                         "Zone 2": col("E_crac_zone2_kWh")}, pal,
                                  y_title="CRAC electricity (kWh)")
        title = "CRAC electricity per zone"
    elif section == "6.2":
        fig = charts.grouped_bars(tags, {"Average": col("T_mean_C"),
                                         "Highest": col("T_max_C")}, pal,
                                  y_title="Server temperature (°C)", fmt=",.1f")
        title = "Predicted server temperature"
    elif section in ("6.3", "6.5"):
        fig = charts.grouped_bars(tags, {"Waiting": col("wait_mean_min"),
                                         "Execution": col("exec_mean_min")}, pal,
                                  y_title="Average time per workload (min)", stacked=True,
                                  fmt=",.1f")
        title = "Completion time from arrival: waiting, then execution"
    else:
        fig = charts.grouped_bars(
            tags, {"IT": col("E_IT_kWh"), "CRAC": col("E_crac_kWh"),
                   "Cold-plate pumps": [v / 1000 for v in col("E_cp_Wh")]}, pal,
            y_title="Electricity (kWh)", stacked=True,
            colors={"IT": pal.components["E_IT_kWh"], "CRAC": pal.components["E_crac_kWh"],
                    "Cold-plate pumps": pal.components["E_cp_kWh"]})
        title = "Electricity by component (carbon follows it, weighted by the hour)"
    st.markdown(f"**{title}**")
    state.chart(fig, key=f"section-chart-{section}")


def _one_zone(scheduled: list[tuple[str, data.Run]], section: ex.Section) -> None:
    """6.1 Test 3: CRAC electricity over the day, one zone against the Base's two summed."""
    by_id = {tid: tag for tag, tid in section.tests}
    runs = dict(scheduled)
    one, base = runs.get(by_id["s1_t3_one_zone"]), runs.get(section.reference)
    if one is None or base is None:
        return
    one_tag = by_id["s1_t3_one_zone"]
    st.markdown(f"**CRAC electricity over the day: {one_tag}, one zone, against the "
                f"{section.reference}'s zones together**")
    state.chart(charts.crac_over_day(
        {f"{one_tag}, one zone": data.crac_over_day(one),
         f"{section.reference}, both zones summed": data.crac_over_day(base)}, state.pal()),
        key="section-one-zone-crac")
    totals = {tag: float(data.crac_over_day(run)["E_crac_kWh"].sum())
              for tag, run in ((one_tag, one), (section.reference, base))}
    st.caption(f"CRAC electricity per {one.dt_seconds / 60:g}-minute period. Over the day: "
               + ", ".join(f"{tag} {v:.3f} kWh" for tag, v in totals.items()) + ". With one "
               "zone, one supply temperature per period serves every server.")


def _servers(loaded: list[tuple[str, data.Run]], section: str) -> None:
    st.markdown("**Per server**")
    stat = st.selectbox("Figure", list(data.SERVER_STATS), key=f"server-stat-{section}",
                        index=list(data.SERVER_STATS).index(data.SECTION_SERVER_STATS[section]),
                        format_func=data.SERVER_STATS.get, width=320)
    long = pd.concat([data.server_stats(run).assign(run=tag) for tag, run in loaded],
                     ignore_index=True)
    first = loaded[0][1]
    pivot = (long.pivot_table(index="s", columns="run", values=stat, sort=False)
             .reindex(columns=[tag for tag, _ in loaded]))
    names = first.servers.set_index("s")
    pivot.insert(0, "Zone", names["zone"])
    if "model" in names:
        pivot.insert(0, "Model", names["model"])
    pivot.insert(0, "Server", names["name"])
    pivot = pivot.loc[first.servers["s"]].reset_index(drop=True)
    fmt = "%d" if stat in ("periods_throttled", "n_workloads") else \
        "%.3f" if stat in ("DPF_min", "DPF_mean", "E_IT_kWh") else "%.1f"
    st.dataframe(pivot, hide_index=True, column_config={
        tag: st.column_config.NumberColumn(tag, format=fmt) for tag, _ in loaded})
    if stat == "n_workloads":
        st.caption("How many of the day's workloads each server ran in each schedule, which "
                   "shows how the work is spread over the servers.")
    zone_runs = [tag for tag, run in loaded
                 if not run.servers.set_index("s")["zone"].equals(names["zone"])]
    if zone_runs:
        st.caption(f"Zones are those of {loaded[0][0]}; {', '.join(zone_runs)} regroups them.")
    st.download_button("Download per-server figures (CSV)",
                       long.rename(columns={"name": "Server", "zone": "Zone", "model": "Model",
                                            "run": "Test",
                                            **data.SERVER_STATS}).drop(columns="s")
                       .to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"chapter6_{section}_servers.csv", mime="text/csv",
                       icon=":material/download:", key=f"dl-servers-{section}")


def _moves(loaded: list[tuple[str, data.Run]], section: str) -> None:
    st.markdown("**Workloads: original and new server and zone**")
    frames = []
    for tag, run in loaded:
        t = data.reassignment_table(run)
        if not t.empty:
            frames.append(t.assign(Test=tag))
    if not frames:
        st.caption("These runs record no reassignment table.")
        return
    every = pd.concat(frames, ignore_index=True)
    every = every[["Test", *[c for c in every.columns if c != "Test"]]]
    counts = every.groupby("Test", sort=False).agg(
        moved=("Moved", lambda m: int((m == "yes").sum())),
        cross=("Cross-zone", lambda m: int((m == "yes").sum())))
    st.caption(" · ".join(f"{tag}: {r.moved} moved, {r.cross} to another zone"
                          for tag, r in counts.iterrows()))
    only = st.toggle("Only moved workloads", value=bool(counts["moved"].sum()),
                     key=f"only-moved-{section}")
    shown = every[every["Moved"] == "yes"] if only else every
    if shown.empty:
        st.caption("No run of this section moves a workload; every workload stays on the "
                   "server it starts on.")
    else:
        st.dataframe(shown, hide_index=True)
    st.download_button("Download the workload table (CSV)",
                       every.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"chapter6_{section}_workloads.csv", mime="text/csv",
                       icon=":material/download:", key=f"dl-moves-{section}")


def _this_configuration(table, cat, config: ex.Configuration, section: ex.Section) -> None:
    tests = [ex.TEST_BY_ID[tid] for _, tid in section.tests]
    # The Base applies everywhere; a section applies when one of its other tests does.
    if not any(ex.applicable(t, config) for t in tests[1:]):
        needs = next(t.needs for t in tests[1:] if t.needs)
        st.info(f"{section.key} does not apply to {config.label}: {NOT_APPLICABLE[needs]}.")
        return
    if config.key not in data.configs_with_runs(cat):
        st.info(f"{config.label} is not run in this release: no test of it has a run.",
                icon=":material/do_not_disturb_on:")
        return
    rows = _rows(table, config, section.key)
    shown = _shown(rows, section)
    changes = st.toggle(f"Show change against {reference_text(section)} (%)",
                        key=f"changes-{section.key}")
    st.dataframe(_comparison(rows, section, changes), hide_index=True,
                 column_config={"Measure": st.column_config.TextColumn(pinned=True)})
    missing = shown[~data.has_result(shown)]
    if not missing.empty:
        st.caption(" · ".join(f"{r.tag}: {r.status}" for r in missing.itertuples()) + ".")
    gap_warning(shown)
    stuck_notice(shown, each=True)
    st.download_button("Download this comparison (CSV)",
                       csv_bytes(shown, data.CHAPTER6_COLUMNS),
                       file_name=f"chapter6_{section.key}_{config.key}.csv", mime="text/csv",
                       icon=":material/download:", key=f"dl-section-{section.key}",
                       help="Every column of the results table for these runs, full precision.")

    loaded = _loaded(rows, cat, config, section)
    if not loaded:
        st.info(f"No run of {section.key} for {config.label} yet.")
        return
    _same_schedules(loaded, section)
    order = [tag for tag, _ in section.shown]
    loaded = sorted(loaded, key=lambda pair: order.index(pair[0]))
    # a stuck run has no full-day schedule: no bars, nothing per server or per workload
    scheduled = [(tag, run) for tag, run in loaded if run.has_optimized]
    if not scheduled:
        st.caption("No run of this section has a full-day schedule, so there is no chart, "
                   "no per-server figures and no workload moves to show.")
        return
    left_out = [tag for tag, run in loaded if not run.has_optimized]
    if left_out:
        st.caption(f"Left out of the chart and the tables below, with no full-day schedule: "
                   f"{', '.join(left_out)}.")
    _chart(shown, section.key)
    if section.key == "6.1":
        _one_zone(scheduled, section)
    _servers(scheduled, section.key)
    if section.key in MOVES:
        _moves(scheduled, section.key)


def _across(table: pd.DataFrame, section: ex.Section, scope: state.Scope) -> None:
    """One measure of the section, Base and tests across, for every server count on one load
    level, or for every load level of one server count."""
    if scope.fleet == state.ACROSS:
        level = ex.LEVEL_BY_KEY[scope.level]
        rows = table[(table["section"] == section.key) & (table["level"] == level.label)]
        by, header, what = "servers", "Servers", f"server_counts_{level.key}"
        st.caption(f"{level.label}: {level.description}.")
    else:
        fleet = ex.FLEETS[scope.fleet]
        rows = table[(table["section"] == section.key) & (table["servers"] == fleet.size_label)]
        by, header, what = "level", "Load level", f"levels_{fleet.fleet_key}"
        st.caption(f"{fleet.size_label}: {data.fleet_text(fleet)}. Each day's workloads are "
                   "drawn until peak demand reaches its share of the fleet's cores or memory, "
                   "whichever fills first: " + ", ".join(f"{lv.label.lower()} {lv.target:.0%}"
                                               for lv in ex.LEVELS) + ".")
    # numbers only: the water cost reads "no price set" until the group gives a water price
    measures = [k for k in data.SECTION_MEASURES[section.key] if k in data.CHAPTER6_METRICS]
    measure = st.selectbox("Measure", measures, format_func=data.CHAPTER6_COLUMNS.get,
                           key=f"across-measure-{section.key}", width=420)
    grid = (rows.assign(value=pd.to_numeric(rows[measure], errors="coerce"))
            .pivot_table(index=by, columns="tag", values="value", sort=False, dropna=False))
    order = [t for t, _ in section.shown]
    grid = grid.reindex(columns=order)
    grid = grid.dropna(how="all")
    if grid.empty:
        st.info("No run of this section yet.")
        return
    shown = grid.map(lambda v: fmt_value(measure, v)).reset_index()
    st.dataframe(shown.rename(columns={by: header}), hide_index=True)
    names = {tag: ex.TEST_BY_ID[tid].name for tag, tid in section.tests}
    st.caption(" · ".join(f"**{tag}** " + (names[tag] if names[tag] != BASE
                                           else f"the {BASE}, the full model")
                          for tag in order if tag != BASE))
    fmt = ",.0f" if FORMATS.get(measure) == "%d" else ",.3f"
    fig = charts.grouped_bars(list(grid.index), {t: grid[t].tolist() for t in grid.columns},
                              state.pal(), y_title=data.CHAPTER6_COLUMNS[measure], fmt=fmt)
    state.chart(fig, key=f"across-chart-{section.key}")
    st.download_button("Download (CSV)",
                       grid.reset_index().rename(columns={by: header})
                       .to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"chapter6_{section.key}_{measure}_{what}.csv",
                       mime="text/csv", icon=":material/download:",
                       key=f"dl-across-{section.key}")


def page(key: str) -> Callable[[], None]:
    section = ex.SECTION_BY_KEY[key]

    def render() -> None:
        st.title(f"{section.key} {section.title}")
        st.markdown(f"*{section.question}*")
        st.caption(f"**Goal:** {section.goal} {section.note}")
        if reference_note(section):
            st.info(reference_note(section), icon=":material/info:")
        table, cat = state.chapter6()
        scope = state.pick_scope(key, across=True)
        config = scope.config
        if config is None:
            _across(table, section, scope)
        else:
            level = ex.LEVEL_BY_KEY[config.level]
            st.caption(f"Servers: {data.fleet_text(config)}. {level.label}: "
                       f"{level.description}.")
            _this_configuration(table, cat, config, section)
        st.caption(NOTES)

    render.__name__ = f"section_{key.replace('.', '_')}"     # Streamlit names pages by it
    return render
