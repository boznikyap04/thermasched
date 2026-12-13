"""Dashboard loaders (dashboard/data.py) against the real folders under results/."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from dashboard import data
from scheduler import experiments as ex
from scheduler.pertick import run_per_tick

# The runs on the site, and the runs taken off it on 2026-10-25 (small, infeasible and older
# runs the loader tests use).
RUNS = data.discover_runs()
ARCHIVE_DIR = data.REPO_ROOT / "archive" / "results_2026-10-25"
ARCHIVED = data.discover_runs(ARCHIVE_DIR)
BY_KEY = {r.key: r for r in RUNS + ARCHIVED}
INFEASIBLE = "archive-small/infeasible_demo_hmin20"
CONSOLIDATED6_FREE = "archive-consolidated6/least_loaded_base18_free_optimize"
SMALL_FREE = "archive-small/least_loaded_base18_free_optimize"
FASTEST = "archive-small/fastest_first_base27_free_optimize"
COLD_PLATES = "servers6_light/base"          # Base, light day: cold plates on, a full day
SERVERS6_BASE = "servers6/base"
FULL_DAY = "servers6_light/base"             # a per-tick run with a full-day schedule
# A run stuck at a tick on the 60 s cap (6.4 Test 2 on the heavy day), and the summary of a
# 1.4.0 run with no valid schedule at its tick (6.4 Test 1 on the heavy day, cold plates off:
# deadlines vs. server capacity), kept as a fixture since its re-run finishes the day.
STUCK_AT_CAP = "servers6_heavy/s4_t2_blind"
STUCK_INVALID = Path(__file__).parent / "fixtures" / "stuck_no_valid_schedule.json"
NOT_RELABELLED = "servers10/base"            # a 1.7.0 run, solved as 1.6.0 and so labelled

pytestmark = pytest.mark.skipif(not RUNS, reason="no run outputs under results/")


@pytest.fixture(scope="module")
def loaded():
    cache: dict[str, data.Run] = {}

    def get(key: str) -> data.Run:
        if key not in cache:
            cache[key] = data.load_run(BY_KEY[key].path)
        return cache[key]
    return get


# -- run discovery -------------------------------------------------------------------

def test_discovers_every_run_folder_with_a_summary():
    on_disk = sorted(p.parent for p in data.RESULTS_DIR.glob("*/*/summary.json"))
    assert sorted(r.path for r in RUNS) == on_disk
    assert {INFEASIBLE, CONSOLIDATED6_FREE, SMALL_FREE, FASTEST} <= set(BY_KEY)
    assert ARCHIVED == sorted(ARCHIVED, key=data.run_order)  # current scenarios, then archives
    archived = [data.is_archive(r.scenario) for r in ARCHIVED]
    assert archived == sorted(archived)
    assert all(r.key == f"{r.scenario}/{r.name}" for r in RUNS)


def test_discovery_of_missing_or_empty_results_dir(tmp_path):
    assert data.discover_runs(tmp_path / "nope") == []
    assert data.discover_runs(tmp_path) == []
    (tmp_path / "small" / "half_written").mkdir(parents=True)   # no summary.json yet
    assert data.discover_runs(tmp_path) == []


@pytest.mark.parametrize("key", sorted(BY_KEY))
def test_every_run_loads(loaded, key):
    run = loaded(key)
    assert run.variants[0] == "baseline"
    assert set(run.period["variant"]) == set(run.variants)
    assert not run.server_period["name"].isna().any()
    assert not run.period["time"].isna().any()
    kpis = data.kpi_frame(run.summary)
    assert {"carbon_kg", "E_total_kWh", "hottest_T_C", "n_reassigned"} <= set(kpis["key"])
    if run.has_optimized:
        assert not kpis["value"].isna().any()


# -- missing optimized/ ------------------------------------------------------------

def test_infeasible_run_has_baseline_only(loaded):
    run = loaded(INFEASIBLE)
    assert not (run.ref.path / "optimized").exists()
    assert run.variants == ("baseline",)
    assert not run.has_optimized
    assert run.solver["status"] == "infeasible"
    for df in (run.period, run.server_period, run.zone_period, run.schedule,
               run.compliance_servers, run.compliance_zones, run.compliance_workloads):
        assert set(df["variant"]) == {"baseline"}
    # comparison_period.csv exists, with blank optimized columns
    assert run.comparison_period["optimized_carbon_g"].isna().all()


def test_infeasible_run_limits(loaded):
    run = loaded(INFEASIBLE)
    kpis = data.kpi_frame(run.summary)
    assert kpis["value"].isna().all() and kpis["diff"].isna().all()
    diag = data.infeasibility_frame(run.summary)
    assert dict(zip(diag["family"], diag["result"]))["thermal_cap"] == "feasible"
    assert run.thermal_cap_C == 70.0 and run.H_min_C == pytest.approx(20.0)


def test_compare_runs_handles_infeasible(loaded):
    df = data.compare_runs([r for r in ARCHIVED if r.scenario == "archive-small"]).set_index("run")
    assert np.isnan(df.loc["infeasible_demo_hmin20", "carbon_saved_pct"])
    assert df.loc["infeasible_demo_hmin20", "status"] == "infeasible"
    assert df.loc["least_loaded_base18_free_optimize", "carbon_saved_pct"] > 0


# -- all-zero and unmodelled columns -------------------------------------------------

def test_is_all_zero():
    assert data.is_all_zero(pd.Series([0.0, 0, -0.0]))
    assert data.is_all_zero(pd.Series(["not modelled"] * 3))
    assert data.is_all_zero(pd.Series([0.0, np.nan]))
    assert not data.is_all_zero(pd.Series([0.0, 1e-3]))


NO_COLD_PLATES = sorted(k for k, r in BY_KEY.items()
                        if not data.load_summary(r.path)["settings"].get("cold_plates"))


@pytest.mark.parametrize("key", NO_COLD_PLATES)
def test_unmodelled_columns_are_hidden(loaded, key):
    run = loaded(key)
    assert not run.settings["cold_plates"] and not run.settings["fan_power"]
    assert data.active_energy_components(run) == ["E_IT_kWh", "E_crac_kWh"]
    assert data.nonzero_columns(run.zone_period, ["Q_crac_kW", "P_fan_kW", "airflow"]) == \
        ["Q_crac_kW"]
    assert data.nonzero_columns(run.server_period, ["P_IT_W", "Q_cp_W"]) == ["P_IT_W"]
    kpis = data.kpi_frame(run.summary)
    assert not {"E_cp_kWh", "E_fan_kWh"} & set(kpis["key"])
    # "not modelled" airflow is turned into a numeric (all-NaN) column
    assert run.zone_period["airflow"].dtype.kind == "f"
    assert run.summary["model_note"]


# -- time mapping --------------------------------------------------------------------

def test_six_server_clock_covers_24_hours_from_6am(loaded):
    run = loaded(SERVERS6_BASE)
    clock = run.clock
    assert len(clock) == 288 and clock["t"].tolist() == list(range(1, 289))
    # hour_local is the middle of each 5-minute period
    assert clock["clock"].iloc[0] == "06:02" and clock["clock"].iloc[-1] == "05:57"
    step = clock["time"].diff().dropna()
    assert (step == pd.Timedelta(minutes=5)).all()        # rolls past midnight, no jump back
    assert clock["time"].iloc[-1].day == clock["time"].iloc[0].day + 1
    bound = data.period_bounds(clock, run.dt_seconds)
    assert bound([1])[0].strftime("%H:%M") == "06:00"
    assert bound([289])[0] - bound([1])[0] == pd.Timedelta(hours=24)


def test_small_clock_and_time_on_frames(loaded):
    run = loaded(SMALL_FREE)
    assert run.clock["clock"].iloc[0] == "12:02" and run.clock["clock"].iloc[-1] == "19:57"
    sp = run.server_period
    row = sp[(sp["t"] == 13)].iloc[0]
    assert row["clock"] == "13:02"
    carbon = pd.read_csv(data.SCENARIOS_DIR / "small" / "carbon.csv")
    hours = run.clock["time"].dt.hour + run.clock["time"].dt.minute / 60 \
        + run.clock["time"].dt.second / 3600
    assert np.allclose(hours, carbon["hour_local"], atol=0.001)


def test_hours_to_clock_rolls_over_midnight():
    ts = data.hours_to_clock(pd.Series([23.875, 23.958, 0.042, 0.125]))
    assert ts.dt.strftime("%H:%M:%S").tolist() == ["23:52:30", "23:57:30", "00:02:30",
                                                     "00:07:30"]
    assert (ts.diff().dropna() == pd.Timedelta(minutes=5)).all()


def test_clock_without_carbon_csv(tmp_path):
    clock = data.load_clock("missing", T=4, dt_seconds=300, scenarios_dir=tmp_path)
    assert clock["clock"].tolist() == ["00:02", "00:07", "00:12", "00:17"]


# -- names and derived views ---------------------------------------------------------

def test_server_names_and_zones_from_scenario(loaded):
    run = loaded(CONSOLIDATED6_FREE)
    servers = pd.read_csv(data.REPO_ROOT / "archive" / "scenarios_516GB" / "consolidated6" / "servers.csv")
    assert dict(zip(run.servers["s"], run.servers["name"])) == \
        dict(zip(servers["s"], servers["server"]))
    assert run.server_name(1) == "qh2-rcc188"
    assert run.servers["zone"].is_monotonic_increasing          # grouped by zone
    assert run.servers["label"].iloc[0].endswith("(Z1)")
    sch = run.schedule
    assert not sch["server_name"].isna().any()


def _scenario_servers(root, with_model: bool):
    df = pd.DataFrame({"s": [1, 2, 3], "server": ["qh2-rcc120", "qh2-rcc121", "qh2-rcc210"],
                       "zone": [1, 2, 1], "N_cores": [64, 64, 80]})
    if with_model:
        df.insert(2, "model", ["R840", "R840", "C6320"])
    (root / "fleet").mkdir()
    df.to_csv(root / "fleet" / "servers.csv", index=False)


def test_server_model_from_scenario(tmp_path):
    _scenario_servers(tmp_path, with_model=True)
    servers = data.load_servers("fleet", scenarios_dir=tmp_path)
    assert dict(zip(servers["s"], servers["model"])) == {1: "R840", 2: "R840", 3: "C6320"}
    assert data.server_columns(servers) == ["s", "name", "zone", "model"]


def test_scenario_without_model_column_still_loads(tmp_path):
    # scenarios built before release 1.4.0 have no model column
    _scenario_servers(tmp_path, with_model=False)
    servers = data.load_servers("fleet", scenarios_dir=tmp_path)
    assert "model" not in servers
    assert data.server_columns(servers) == ["s", "name", "zone"]
    assert servers["label"].tolist() == ["qh2-rcc120 (Z1)", "qh2-rcc210 (Z1)", "qh2-rcc121 (Z2)"]


def test_fleet_captions_follow_the_tiers():
    # The clocks are read from ex.TIERS: 2.1 / 2.4 / 2.6 GHz once the R840 + C6320 fleet of
    # release 1.4.0 is in scheduler/experiments.py.
    from scheduler import experiments as ex
    fast = f"{ex.TIERS[ex.COLD_PLATE_TIER] / 1000:.1f} GHz"
    assert data.cold_plate_server_text() == f"a C6320 at {fast}"
    text = data.fleet_text(ex.configuration("servers10"))
    parts = text.split(" · ")
    assert len(parts) == 3
    for part, tier in zip(parts, ex.TIERS):
        n = ex.configuration("servers10").tiers.count(tier)
        assert part.startswith(f"{n} {tier} ({data.TIER_MODELS[tier]}, {data.tier_ghz(tier)}")
    assert parts[-1].endswith(f"C6320, {fast}, cold plate)")
    assert data.fleet_text(ex.configuration("servers2")) == \
        f"2 mid (R840, {ex.TIERS['mid'] / 1000:.1f} GHz)"
    assert "MHz" not in text


def test_kpis_match_summary(loaded):
    kpis = data.kpi_frame(loaded(CONSOLIDATED6_FREE).summary).set_index("key")
    assert kpis.loc["min_headroom_C", "better"] == "higher"
    assert list(kpis.index) == ["carbon_kg", "E_total_kWh", "E_IT_kWh", "E_crac_kWh",
                                "hottest_T_C", "min_headroom_C", "n_late", "n_reassigned"]
    assert kpis["base"].isna().all() and kpis["pct"].isna().all()     # nothing to compare


def test_pump_energy_kpi_is_in_wh():
    summary = data.load_summary(BY_KEY[COLD_PLATES].path) if COLD_PLATES in BY_KEY else None
    if summary is None:
        pytest.skip("the 6.2 cold-plate run is not under results/")
    row = data.kpi_frame(summary).set_index("key").loc["E_cp_kWh"]
    assert row["unit"] == "Wh"
    assert row["value"] == pytest.approx(summary["optimized"]["metrics"]["E_cp_kWh"] * 1000)


def test_kpis_against_the_base():
    def summary(carbon, late):
        return {"has_optimized_schedule": True,
                "optimized": {"metrics": {"carbon_kg": carbon, "n_late": late}}}
    kpis = data.kpi_frame(summary(30.0, 0), summary(40.0, 0)).set_index("key")
    assert kpis.loc["carbon_kg", "value"] == 30.0 and kpis.loc["carbon_kg", "base"] == 40.0
    assert kpis.loc["carbon_kg", "diff"] == pytest.approx(-10.0)
    assert kpis.loc["carbon_kg", "pct"] == pytest.approx(-25.0)
    assert kpis.loc["n_late", "diff"] == 0 and pd.isna(kpis.loc["n_late", "pct"])  # base 0
    no_schedule = {"has_optimized_schedule": False, "optimized": None}
    assert data.kpi_frame(summary(30.0, 0), no_schedule)["base"].isna().all()


def test_server_stats_match_server_period(loaded):
    run = loaded(SMALL_FREE)
    stats = data.server_stats(run).set_index("s")
    sp = run.server_period[run.server_period["variant"] == "optimized"]
    assert list(stats.index) == run.servers["s"].tolist()
    assert set(data.SERVER_STATS) <= set(stats.columns)
    for s, g in sp.groupby("s"):
        assert stats.loc[s, "T_max_C"] == g["temperature_C"].max()
        assert stats.loc[s, "util_max_pct"] == pytest.approx(g["utilization"].max() * 100)
        assert stats.loc[s, "E_IT_kWh"] == pytest.approx(g["P_IT_W"].sum() * run.dt_seconds
                                                         / 3.6e6)
    assert data.server_stats(loaded(INFEASIBLE)).empty


def test_gantt_lanes_never_overlap(loaded):
    run = loaded(SMALL_FREE)
    sch = run.schedule.copy()
    sch["lane"] = data.gantt_lanes(sch)
    assert (sch["lane"] >= 0).all()
    for _, g in sch.groupby(["variant", "server", "lane"]):
        g = g.sort_values("start")
        assert (g["start"].iloc[1:].to_numpy() >= g["finish"].iloc[:-1].to_numpy()).all()


def test_throttling_and_checks(loaded):
    run = loaded(FASTEST)
    thr = data.throttled_servers(run).set_index("variant")
    assert thr.loc["baseline", "periods_throttled"] == 60
    if run.has_optimized:
        assert thr.loc["optimized", "min_DPF"] < 1
    assert data.throttled_servers(loaded(CONSOLIDATED6_FREE)).empty
    checks = data.checks_frame(loaded(CONSOLIDATED6_FREE).summary)
    assert checks["passed"].tolist() == [True, True, True]


def test_unzipped_export_carries_its_scenario(tmp_path):
    """A run export unzipped into results/ shows server names and clock times even when
    the scenario is not in scenarios/ (a scenario built in a notebook elsewhere)."""
    import io
    import zipfile

    from dashboard import uploads

    src = ARCHIVE_DIR / "archive-small"
    run_dir = next(p.parent for p in sorted(src.glob("*/summary.json")))
    ref = data.RunRef("small", run_dir.name, run_dir)
    zipfile.ZipFile(io.BytesIO(uploads.runs_zip([(ref, data.SCENARIOS_DIR)]))).extractall(
        tmp_path / "results")
    empty = tmp_path / "scenarios"
    empty.mkdir()

    run = data.load_run(tmp_path / "results" / "small" / run_dir.name, empty)
    expected = data.load_run(run_dir)
    assert run.servers["name"].tolist() == expected.servers["name"].tolist()
    assert run.period["clock"].tolist() == expected.period["clock"].tolist()
    assert run.period["clock"].iloc[0] == "12:02"


# -- provenance ------------------------------------------------------------------------

def test_runs_from_before_versioning_still_load():
    """Older summary.json layouts keep opening: the archived runs predate 1.0.0."""
    archived = data.discover_runs(data.REPO_ROOT / "archive" / "results_2026-10-13")
    assert archived
    for ref in archived:
        run = data.load_run(ref.path)
        assert run.provenance == {}
        assert data.UNVERSIONED in data.provenance_caption(run.summary)
        assert data.provenance_warnings(run.summary) == []


def test_archived_scenarios_come_last_and_use_the_real_scenario(tmp_path):
    """results/archive-<scenario>/ is listed after the current scenarios, and its runs read
    server names and the clock from the scenario named in summary.json."""
    import shutil
    from dashboard.uploads import runs_zip
    import zipfile, io
    src = BY_KEY[SMALL_FREE].path
    shutil.copytree(src, tmp_path / "small" / "new_run")
    shutil.copytree(src, tmp_path / "archive-small" / "old_run")
    refs = data.discover_runs(tmp_path)
    assert [r.scenario for r in refs] == ["small", "archive-small"]
    run = data.load_run(refs[1].path)
    assert not run.servers["name"].str.startswith("server ").any()
    names = zipfile.ZipFile(io.BytesIO(runs_zip([(refs[1], data.SCENARIOS_DIR)]))).namelist()
    assert "small/old_run/summary.json" in names
    assert "small/servers.csv" in names and "small/carbon.csv" in names


def test_provenance_warnings():
    from scheduler.build import scenario_fingerprint
    here = scenario_fingerprint(data.SCENARIOS_DIR / "small")
    summary = {"scenario": {"name": "small"},
               "provenance": {"schema_version": 1, "thermasched_version": "1.0.0",
                              "made_with": "notebook", "scenario_fingerprint": here}}
    assert data.provenance_warnings(summary) == []
    assert "in the notebook" in data.provenance_caption(summary)
    other = {**summary, "provenance": {**summary["provenance"], "scenario_fingerprint": "0" * 12}}
    assert "different build of `small`" in data.provenance_warnings(other)[0]
    newer = {**summary, "provenance": {**summary["provenance"], "schema_version": 99}}
    assert "newer" in data.provenance_warnings(newer)[0]


# -- Chapter 6: configurations, tests and the results table -------------------------------

BASE = SERVERS6_BASE        # the servers6 Base (cold plates on), a full day
# Per-tick runs on the site, by their test: each folder holds the run of its test.
SERVERS10_TESTS = {
    "servers10/base": "base", "servers10/s1_t1_zones": "s1_t1_zones",
    "servers10/s1_t2_same_zone": "s1_t2_same_zone",
    "servers10/s2_t1_crac": "s2_t1_crac", "servers10/s2_t2_cold_plate": "s2_t2_cold_plate",
    "servers10/s3_t2_hmin_med": "s3_t2_hmin_med", "servers10/s3_t3_hmin_low": "s3_t3_hmin_low",
    "servers10/s4_t1_no_moves": "s4_t1_no_moves", "servers10/s4_t2_blind": "s4_t2_blind",
    "servers10/s4_t3a_ci_flat": "s4_t3a_ci_flat", "servers10/s4_t3b_ci_swing": "s4_t3b_ci_swing",
    "servers10/s3_t1_hmin_high": "s3_t1_hmin_high",
    "servers6/base": "base", "servers6/s4_t1_no_moves": "s4_t1_no_moves",
}
needs_site_runs = pytest.mark.skipif(not set(SERVERS10_TESTS) <= set(BY_KEY),
                                     reason="the Chapter 6 runs are not under results/")


@needs_site_runs
@pytest.mark.parametrize("key", sorted(SERVERS10_TESTS))
def test_each_site_run_matches_the_test_in_its_folder_name(key):
    ref = BY_KEY[key]
    info = data.run_info(ref)
    assert info.config.key == ref.scenario                  # results/<configuration>/
    assert [t.id for t in info.tests] == [SERVERS10_TESTS[key]] == [ref.name]


@needs_site_runs
def test_validation_runs_match_no_test_but_their_configuration():
    for ref in RUNS:
        if ref.name.startswith("v_"):
            info = data.run_info(ref)
            assert info.config.key == "servers10" and info.tests == ()


def test_archived_runs_get_no_configuration():
    for ref in ARCHIVED:
        if data.is_archive(ref.scenario):
            assert data.run_info(ref).config is None, ref.key


@needs_site_runs
def test_run_titles():
    infos = data.run_infos(RUNS)
    ref = BY_KEY["servers10/s1_t1_zones"]
    assert data.run_title(infos[ref.key], ref) == \
        "6.1 · Test 1 · Same-type servers regrouped into one zone"
    assert data.run_long_title(infos[ref.key], ref).startswith("10 servers · normal day · 6.1 · Test 1")
    base = BY_KEY["servers10/base"]
    assert data.run_title(infos[base.key], base) == "Base (also 6.5 Model C)"
    row = data.compare_runs([base]).iloc[0]
    assert (row["configuration"], row["test"]) == ("10 servers · normal day",
                                                   "Base (also 6.5 Model C)")


@needs_site_runs
def test_chapter6_table_rows_and_columns():
    from scheduler import experiments as ex
    table = data.chapter6_table(RUNS)
    per_config = sum(len(s.tests) for s in ex.SECTIONS)
    assert len(table) == per_config * len(ex.CONFIGURATIONS)
    assert list(table.columns) == list(data.CHAPTER6_COLUMNS)
    ten = table[table["configuration"] == "10 servers · normal day"]
    assert (ten["servers"] == "10 servers").all() and (ten["level"] == "Normal day").all()
    assert list(zip(ten["section"], ten["tag"])) == \
        [(s.key, tag) for s in ex.SECTIONS for tag, _ in s.tests]
    # One base run is the reference (first row) of every section.
    firsts = ten.groupby("section", sort=False)["run"].first()
    assert firsts["6.1"] == firsts["6.2"] == firsts["6.3"] == firsts["6.4"] == "base"
    # in 6.5 the reference is tagged Model C, and it is the same base run
    c = ten[(ten["section"] == "6.5") & (ten["tag"] == "Model C")]
    assert c.index[0] == ten[ten["section"] == "6.5"].index[0]
    assert c["label"].tolist() == ["Base"] and c["run"].tolist() == [firsts["6.1"]]
    for _, row in table.iterrows():
        if row["run"] is None or pd.isna(row["run"]):
            assert row["status"] in data.NO_RUN
            assert row[list(data.CHAPTER6_METRICS)].isna().all()
        else:
            assert row["status"] not in data.NO_RUN
    status = table.set_index(["configuration", "section", "tag"])["status"]
    assert status["6 servers · normal day", "6.3", "Test 1"] == "time_limit"
    assert status["6 servers · normal day", "6.4", "Test 1"] == "optimal"
    # stuck at tick 152 (no schedule within the cap): a run with no optimized schedule
    assert status["10 servers · heavy day", "6.4", "Test 2"] == "no_solution"
    assert status["10 servers · heavy day", "6.4", "Test 1"] == "infeasible"    # stuck, tick 71
    # the 2-server fleet (1.8.0 batch): 6.1 Tests 1 and 3 are one run on two servers
    assert status["2 servers · normal day", "6.1", "Test 1"] == "optimal"
    # 6.2's Base is the shared Base; its tests need a cold plate, which 2 servers lack
    assert status["2 servers · normal day", "6.2", "Base"] == "optimal"
    assert status["2 servers · normal day", "6.2", "Test 1"] == data.NOT_APPLICABLE
    assert status["2 servers · heavy day", "6.1", "Base"] == "optimal"


@needs_site_runs
def test_chapter6_base_row_matches_summary_and_schedule():
    ref = BY_KEY[BASE]
    summary = data.load_summary(ref.path)
    row = data.chapter6_row(ref, summary)
    tot, met = summary["optimized"]["totals"], summary["optimized"]["metrics"]
    assert row["release"] == summary["provenance"]["thermasched_version"]
    assert [row["E_crac_zone1_kWh"], row["E_crac_zone2_kWh"]] == tot["E_crac_by_zone_kWh"][:2]
    assert row["E_crac_kWh"] == tot["E_crac_kWh"]
    assert row["E_IT_kWh"] == tot["E_IT_kWh"] and row["E_total_kWh"] == tot["E_total_kWh"]
    assert row["E_cp_Wh"] == pytest.approx(tot["E_cp_kWh"] * 1000)
    assert row["carbon_kg"] == pytest.approx(26.757, abs=1e-3) == tot["carbon_kg"]
    assert row["T_mean_C"] == met["mean_T_C"]
    assert row["T_max_C"] == pytest.approx(75.57, abs=0.05) == met["hottest_T_C"]
    assert row["n_moved_server"] == met["n_reassigned"]
    assert row["n_moved_zone"] == met["n_cross_zone"]
    assert row["n_late"] == met["n_late"] and row["n_throttled_servers"] == \
        met["n_throttled_servers"]
    assert row["pct_late"] == pytest.approx(met["n_late"] / summary["scenario"]["I"] * 100)
    assert (row["status"], row["mip_gap"]) == (summary["solver"]["status"],
                                               summary["solver"]["mip_gap"])
    # a per-tick run: the whole-day limit plays no part, the per-tick cap does
    assert row["time_limit_s"] is None and row["tick_time_limit_s"] == 60.0

    # By hand from schedule.csv and server_period.csv.
    sch = pd.read_csv(ref.path / "optimized" / "schedule.csv")
    sp = pd.read_csv(ref.path / "optimized" / "server_period.csv")
    placed = sch[sch["placed"] == 1]
    assert row["n_unplaced"] == len(sch) - len(placed) == 0
    assert (placed["wait"] == placed["start"] - placed["arrival"]).all()
    assert row["wait_mean_min"] == pytest.approx(placed["wait"].mean() * 5)
    assert row["wait_max_min"] == placed["wait"].max() * 5
    turnaround = placed["finish"] - placed["arrival"]
    assert row["turnaround_mean_min"] == pytest.approx(turnaround.mean() * 5)
    assert row["turnaround_max_min"] == turnaround.max() * 5
    assert row["exec_mean_min"] == pytest.approx(sch["periods_run"].mean() * 5)
    assert row["util_mean_pct"] == pytest.approx(sp["utilization"].mean() * 100)
    assert row["H_mean_C"] == pytest.approx(sp["headroom_C"].mean())
    # the hottest server passes T_dvfs (75 C) at 75.57 C, so it slows a little
    assert row["DPF_min"] == sp["DPF"].min() == pytest.approx(0.9914, abs=1e-4)
    assert row["E_cooling_kWh"] == pytest.approx(row["E_crac_kWh"] + row["E_cp_Wh"] / 1000)


@needs_site_runs
def test_chapter6_changes_against_section_reference():
    table = data.chapter6_table(RUNS)
    changes = data.chapter6_changes(table)
    metrics = list(data.CHAPTER6_METRICS)
    for _, idx in table.groupby(["configuration", "section"], sort=False).groups.items():
        ref = changes.loc[idx[0], metrics]
        assert (ref.dropna() == 0).all()
        # a Base with a full-day schedule has values; a stuck Base has none
        if data.has_result(table.loc[[idx[0]]]).iloc[0] and \
                not data.is_stuck(table.loc[[idx[0]]]).iloc[0]:
            assert ref.notna().any()
        else:
            assert changes.loc[idx, metrics].isna().all().all()
    others = [c for c in table.columns if c not in metrics]
    pd.testing.assert_frame_equal(changes[others], table[others])
    light_61 = table.index[(table["configuration"] == "6 servers · light day")
                           & (table["section"] == "6.1")]
    base, zones = light_61[0], light_61[1]      # the Base, then Test 1
    assert changes.at[zones, "E_crac_zone1_kWh"] == pytest.approx(
        (table.at[zones, "E_crac_zone1_kWh"] / table.at[base, "E_crac_zone1_kWh"] - 1) * 100)


def test_chapter6_uses_the_newest_matching_run(tmp_path):
    """Several runs match a test: the table shows the newest, and the catalogue lists every
    match. The folder name decides nothing."""
    import json
    import shutil
    if BASE not in BY_KEY:
        pytest.skip("the servers6 base run is not under results/")
    for name, created in (("old", "2026-01-01T00:00:00Z"), ("new", "2026-12-01T00:00:00Z")):
        dst = tmp_path / "anything" / name
        shutil.copytree(BY_KEY[BASE].path, dst)
        summary = json.loads((dst / "summary.json").read_text())
        summary["provenance"]["created_utc"] = created
        (dst / "summary.json").write_text(json.dumps(summary))
    runs = data.discover_runs(tmp_path)
    cat = data.catalogue(runs)
    used, found = cat[("servers6", "base")]
    assert used.name == "new" and [r.name for r in found] == ["old", "new"]
    assert cat[("servers6", "s1_t1_zones")] == (None, [])
    table = data.chapter6_table(runs, configs=["servers6"])
    from scheduler import experiments as ex
    # the Base is the reference of every section (6.1 to 6.5): one row each, one run
    assert table.loc[table["label"] == "Base", "run"].tolist() == ["new"] * len(ex.SECTIONS)
    assert table.loc[table["label"] == "Base", "tag"].tolist() == ["Base"] * 4 + ["Model C"]
    groups = data.config_runs(runs)
    assert [r.name for r in groups["servers6"]] == ["new", "old"]   # used first, then older


def _copies(tmp_path, solves) -> list:
    """Copies of the servers6 Base run, each with its settings changed and its date."""
    import shutil
    for name, created, change in solves:
        dst = tmp_path / "servers6" / name
        shutil.copytree(BY_KEY[BASE].path, dst)
        summary = json.loads((dst / "summary.json").read_text())
        summary["provenance"]["created_utc"] = created
        summary["settings"].update(change)
        (dst / "summary.json").write_text(json.dumps(summary))
    return data.discover_runs(tmp_path)


def test_a_later_solve_of_the_same_inputs_keeps_the_published_run(tmp_path):
    """6.7 solves the Base twice more; 6.1 to 6.5 keep showing its first solve, and 6.7
    reads all three."""
    if BASE not in BY_KEY:
        pytest.skip("the servers6 base run is not under results/")
    runs = _copies(tmp_path, [("base", "2026-12-01T00:00:00Z", {}),
                              ("base_r2", "2026-12-05T00:00:00Z", {"repeat": 2}),
                              ("base_r3", "2026-12-06T00:00:00Z", {"repeat": 3})])
    used, found = data.catalogue(runs)[("servers6", "base")]
    assert used.name == "base" and len(found) == 3
    scale = data.scale_frame(runs)
    for key, x in (("7c", 2), ("7d", 24)):           # the Base is a point of both series
        d = scale[scale["series"] == key]
        assert d["x"].tolist() == [x] * 3 and d["repeat"].tolist() == [1, 2, 3]
    spread = data.scale_spread(scale, "solve_min")
    assert spread["solves"].tolist() == [3, 3]


def test_model_size_reads_each_setup_by_its_switches(tmp_path):
    """A solve counts for its setup by its settings: a cut day for 7d, a zone map for 7c."""
    if BASE not in BY_KEY:
        pytest.skip("the servers6 base run is not under results/")
    runs = _copies(tmp_path, [("a", "2026-12-05T00:00:00Z", {"horizon_h": 6.0}),
                              ("b", "2026-12-05T00:00:00Z", {"zone_map": [1, 1, 2, 2, 3, 3],
                                                             "repeat": 2})])
    scale = data.scale_frame(runs)
    assert scale[["series", "x", "repeat"]].values.tolist() == [["7c", 3, 2], ["7d", 6, 1]]


@needs_site_runs
def test_config_runs():
    groups = data.config_runs(RUNS)
    assert list(groups) == ["servers10_light", "servers10", "servers10_heavy",
                            "servers6_light", "servers6", "servers6_heavy",
                            "servers2_light", "servers2", "servers2_heavy"]
    every = [r.key for refs in groups.values() for r in refs]
    assert sorted(every) == sorted(r.key for r in RUNS)            # each run once
    from scheduler import experiments as ex
    # the run of each test that has one, in test order; a test without a run (6.5 on 10
    # servers, 6.1 Test 3 until the 1.7.0 re-run) is left out, and every other test of 6.1
    # to 6.4 has its run; then the runs of no test (the round-robin page's baselines)
    cat = data.catalogue(RUNS)
    ran = [t.id for t in ex.TESTS if cat[("servers10", t.id)][0] is not None]
    assert [r.name for r in groups["servers10"]] == \
        ran + ["baseline_least_loaded", "baseline_round_robin"]
    assert set(ran) >= {tid for s in ex.SECTIONS if s.key != "6.5" for _, tid in s.tests
                        if tid != "s1_t3_one_zone"}
    mixed = data.config_runs(RUNS + [r for r in ARCHIVED if r.scenario == "archive-small"])
    assert data.OTHER in mixed


def test_chapter6_row_of_a_run_without_optimized_schedule(loaded):
    run = loaded(INFEASIBLE)
    row = data.chapter6_row(run.ref, run.summary)
    assert row["status"] == "infeasible"
    assert not set(data.CHAPTER6_METRICS) & set(row)


@needs_site_runs
def test_reassignment_table(loaded):
    run = loaded(BASE)
    df = data.reassignment_table(run)
    assert len(df) == run.summary["scenario"]["I"] == 257
    assert set(df["Moved"]) <= {"yes", "no"}
    assert (df["Moved"] == "yes").sum() == run.summary["optimized"]["metrics"]["n_reassigned"]
    assert df["Original server"].notna().all() and df["Final server"].notna().all()
    if INFEASIBLE in BY_KEY:
        assert data.reassignment_table(loaded(INFEASIBLE)).empty


# -- Test charts: a test against its Base --------------------------------------------------

@needs_site_runs
def test_same_schedule(loaded):
    base = loaded(BASE)
    assert data.same_schedule(base, base)
    # On the light day (no tick at the cap) 6.1 Test 1 keeps the Base's schedule; 6.4 Test 3b
    # (deeper carbon swing) changes it, and a stuck run (6.4 Test 3a) has none to compare.
    light = loaded("servers6_light/base")
    assert data.same_schedule(loaded("servers6_light/s1_t1_zones"), light)
    assert not data.same_schedule(loaded("servers6_light/s4_t3b_ci_swing"), light)
    assert not data.same_schedule(loaded("servers6_light/s4_t3a_ci_flat"), light)
    if INFEASIBLE in BY_KEY:
        assert not data.same_schedule(loaded(INFEASIBLE), base)


@needs_site_runs
def test_against_base_stacks_the_two_optimized_schedules(loaded):
    test, base = loaded("servers6_light/s1_t1_zones"), loaded("servers6_light/base")
    pair = data.against_base(test, "Test 1", base)
    assert pair.variants == ("Test 1", data.BASE_LABEL)
    for frame in (pair.period, pair.server_period, pair.zone_period, pair.schedule):
        assert set(frame["variant"]) == {"Test 1", data.BASE_LABEL}
    sp = pair.server_period
    # The Base's rows carry this test's zones (Test 1 regroups them), so servers line up.
    zones = test.servers.set_index("s")["zone"]
    assert (sp["zone"] == sp["s"].map(zones)).all()
    base_rows = sp[sp["variant"] == data.BASE_LABEL].set_index(["s", "t"])["temperature_C"]
    opt = base.server_period[base.server_period["variant"] == "optimized"]
    assert base_rows.sort_index().equals(opt.set_index(["s", "t"])["temperature_C"].sort_index())
    alone = data.against_base(test, "Test 1")
    assert alone.variants == ("Test 1",) and set(alone.period["variant"]) == {"Test 1"}
    assert test.variants == ("baseline", "optimized")       # the loaded run is left as it is


# -- per-tick runs --------------------------------------------------------------------

PER_TICK_SOLVER = {"status": "time_limit", "mip_gap": 0.2462, "solve_time_s": 3851.0}
TICKS = {"n_ticks": 288, "n_ticks_time_limit": 48, "tick_time_limit_s": 60.0,
         "slowest_tick": 110, "slowest_tick_solve_s": 66.0}


def test_per_tick_solver_wording():
    assert data.solver_short(PER_TICK_SOLVER, TICKS) == "48 of 288 ticks at the cap, worst gap 24.62 %"
    assert data.solver_short({"status": "optimal"}, TICKS | {"n_ticks_time_limit": 0}) \
        == "Every tick solved"
    text = data.solver_sentence(PER_TICK_SOLVER, TICKS)
    assert "Re-planned at each of 288 ticks" in text and "60 s per-tick cap" in text
    assert "not proven best" in text and "best possible" not in text
    # a whole-day run keeps its wording
    assert data.solver_short(PER_TICK_SOLVER) == "Stopped at time limit, gap 24.62 %"


def test_per_tick_ticks_without_a_bound(tmp_path):
    """Ticks at the cap that stopped before the solver had a bound: their gap is unknown, so
    the wording counts them apart and ticks.csv keeps their gap empty."""
    some = TICKS | {"n_ticks_no_bound": 2}
    assert data.solver_short(PER_TICK_SOLVER, some) == \
        "48 of 288 ticks at the cap, worst gap 24.62 %, 2 with no bound"
    assert "except 2 that stopped before the solver had a bound" in \
        data.solver_sentence(PER_TICK_SOLVER, some)
    assert "how close their plans are to the best is unknown" in \
        data.solver_sentence(PER_TICK_SOLVER, TICKS | {"n_ticks_no_bound": 48})
    (tmp_path / "ticks.csv").write_text("tick,status,solve_s,mip_gap,n_waiting\n"
                                        "1,optimal,0.5,,0\n2,time_limit,61.0,,3\n"
                                        "3,time_limit,60.5,0.1,4\n")
    gap = data.load_ticks(tmp_path)["mip_gap"]
    assert gap[0] == 0.0 and pd.isna(gap[1]) and gap[2] == 0.1


def test_per_tick_run_in_the_chapter6_table(loaded):
    ref = BY_KEY[FULL_DAY]
    summary = data.load_summary(ref.path)
    assert data.per_tick_info(summary)["n_ticks"] == 288
    row = data.chapter6_row(ref, summary)
    assert row["n_ticks"] == 288 and row["tick_time_limit_s"] == 60.0
    assert row["time_limit_s"] is None          # the whole-day limit plays no part
    ticks = data.load_ticks(ref.path)
    assert len(ticks) == 288 and ticks["mip_gap"].notna().all()


def test_relabelled_run_says_so():
    # no run of 1.7.0 is relabelled; the 1.5.0 runs of 6 servers were (solved as 1.4.0)
    relabelled = {"provenance": {"thermasched_version": "1.5.0", "relabelled_from": "1.4.0"}}
    text = data.provenance_caption(relabelled)
    assert "ThermaSched 1.5.0" in text and "labelled 1.4.0 when solved" in text
    if NOT_RELABELLED in BY_KEY:
        text = data.provenance_caption(data.load_summary(BY_KEY[NOT_RELABELLED].path))
        assert "ThermaSched 1.6.0" in text and "labelled" not in text


# -- stuck runs and configurations not run -------------------------------------------------

def test_stuck_run_says_where_and_why():
    """A per-tick run stuck at a tick is a result: it names the tick and the limit, on the
    60 s cap (a schedule may exist) or with no valid schedule (none exists)."""
    if not {STUCK_AT_CAP, FULL_DAY} <= set(BY_KEY):
        pytest.skip("the servers6 runs are not under results/")
    cap = data.load_summary(BY_KEY[STUCK_AT_CAP].path)
    stuck = data.stuck_info(cap)
    assert stuck["tick"] == 138 and stuck["limits"] == [data.TICK_TIME_LIMIT]
    assert data.stuck_reason(stuck, 60.0) == "no schedule within the 60 s cap"
    ticks = data.per_tick_info(cap)
    assert data.solver_short(cap["solver"], ticks) == \
        "Stuck at tick 138: no schedule within the 60 s cap"
    text = data.stuck_sentence(cap, "10:10")
    assert text.startswith("Stuck at tick 138 of 288 (10:10): the solver found no schedule")
    assert "whether one exists is not known" in text and "137 ticks before it" in text
    assert "no full-day schedule" in data.solver_sentence(cap["solver"], ticks)

    invalid = json.loads(STUCK_INVALID.read_text())
    stuck = data.stuck_info(invalid)
    assert stuck["tick"] == 68
    assert data.stuck_reason(stuck, 60.0) == "no valid schedule (deadlines vs. server capacity)"
    assert "no valid schedule exists for it: relaxing deadlines" in data.stuck_sentence(invalid)
    assert set(data.infeasibility_frame(invalid)["family"]) >= {"deadlines_and_waiting",
                                                                 "capacity"}

    assert data.stuck_info(data.load_summary(BY_KEY[FULL_DAY].path)) is None


def test_stuck_run_in_the_chapter6_table():
    if STUCK_AT_CAP not in BY_KEY:
        pytest.skip("the servers6 runs are not under results/")
    ref = BY_KEY[STUCK_AT_CAP]
    row = data.chapter6_row(ref, data.load_summary(ref.path))
    assert (row["status"], row["stuck_tick"], row["n_ticks"]) == ("no_solution", 138, 138)
    assert row["stuck_reason"] == "no schedule within the 60 s cap"
    assert not set(data.CHAPTER6_METRICS) & set(row)       # no full-day figures
    table = data.chapter6_table(RUNS)
    stuck = table[data.is_stuck(table)]
    assert data.has_result(stuck).all()                     # a stuck run is a result
    heavy = stuck[stuck["configuration"] == "6 servers · heavy day"]
    # on the MacBook re-run (1.7.0), 6.4 Test 2 on the heavy day of 6 servers gets stuck at
    # the cap
    assert sorted(heavy["run"].unique()) == ["s4_t2_blind"]


def test_a_configuration_without_runs_is_not_run_in_this_release():
    from scheduler import experiments as ex
    without_two = [r for r in RUNS if not r.scenario.startswith("servers2")]
    cat = data.catalogue(without_two)
    in_release = data.configs_with_runs(cat)
    assert "servers2_heavy" not in in_release and "servers10_heavy" in in_release
    base = ex.TEST_BY_ID["base"]
    heavy2 = ex.configuration("servers2", "heavy")
    assert data.cell_status(heavy2, base, None, in_release=False) == data.NOT_IN_RELEASE
    assert data.cell_status(heavy2, base, None) == data.NOT_RUN_YET
    table = data.chapter6_table(without_two, configs=["servers2_heavy"])
    assert not data.has_result(table).any()
    assert set(table["status"]) <= {data.NOT_IN_RELEASE, data.NOT_APPLICABLE}


# -- section 6.5: the ablation -------------------------------------------------------------

def test_every_section_has_its_measures_and_per_server_figure():
    from scheduler import experiments as ex
    for section in ex.SECTIONS:
        measures = data.SECTION_MEASURES[section.key]
        # the water cost is the one measure that can read as text: "no price set" without a price
        assert set(measures) - {"water_cost_php"} <= set(data.CHAPTER6_METRICS), section.key
        assert set(data.COST_WATER) <= set(measures), section.key
        assert data.SECTION_SERVER_STATS[section.key] in data.SERVER_STATS, section.key
    # 6.5 answers: carbon; electricity, total and by component; completion, waiting and
    # execution time; late workloads; temperature, time above 75 degC and the cap, and DPF
    assert set(data.SECTION_MEASURES["6.5"]) >= {
        "carbon_kg", "E_total_kWh", "E_IT_kWh", "E_crac_kWh", "E_cp_Wh",
        "turnaround_mean_min", "turnaround_max_min", "wait_mean_min", "n_late", "pct_late",
        "T_max_C", "n_periods_above_dvfs", "n_periods_above_cap", "DPF_min"}
    assert data.SECTION_SERVER_STATS["6.5"] == "n_workloads"     # how the work is spread


@needs_site_runs
def test_periods_above_the_limits_come_from_the_evaluator():
    ref = BY_KEY[BASE]
    summary = data.load_summary(ref.path)
    row = data.chapter6_row(ref, summary)
    met = summary["optimized"]["metrics"]
    assert row["n_periods_above_dvfs"] == met["periods_above_dvfs"] > 0
    assert row["n_periods_above_cap"] == met["periods_above_cap"] == 0
    # by hand: server periods above 75 degC
    sp = pd.read_csv(ref.path / "optimized" / "server_period.csv")
    assert row["n_periods_above_dvfs"] == int((sp["temperature_C"] > 75.0 + 1e-9).sum())


@needs_site_runs
def test_workloads_run_per_server(loaded):
    run = loaded(BASE)
    stats = data.server_stats(run)
    sch = pd.read_csv(run.ref.path / "optimized" / "schedule.csv")
    counts = sch[sch["placed"] == 1]["server"].value_counts()
    assert stats["n_workloads"].sum() == (sch["placed"] == 1).sum() == run.summary["scenario"]["I"]
    assert (stats.set_index("s")["n_workloads"] == stats["s"].map(counts).fillna(0)
            .set_axis(stats["s"])).all()
    assert list(stats.columns) == [*data.server_columns(run.servers), *data.SERVER_STATS]


def _stuck_summary(T: int, tmp_path) -> dict:
    """The summary.json fields the site reads of a per-tick run with the planner without
    slowdown (6.5) on the one-server scenario of the per-tick tests: with a 4-period day the
    work is left after the last tick, with 5 tick 5 has no valid schedule."""
    from scheduler.pertick import per_tick_block
    from scheduler.types import RunSettings
    from tests.test_pertick import _hot_scenario
    st = RunSettings(scenario="hot", supply_temp_mode="fixed", fixed_supply_temp_C=20.0,
                     per_tick=True, planner_dpf=False, mip_rel_gap=1e-9)
    out = run_per_tick(_hot_scenario(T, 1.95), {1: 1}, st, tmp_path / f"T{T}")
    ticks = list(csv.DictReader((tmp_path / f"T{T}" / "ticks.csv").read_text().splitlines()))
    return {"mode": "per_tick", "per_tick": per_tick_block(out, st), "scenario": {"T": T},
            "solver": {"status": out.stuck["status"]}, "has_optimized_schedule": False,
            "ticks_csv": ticks}


def test_stuck_after_the_last_tick(tmp_path):
    """The planner without slowdown left work after the last tick: every tick had a schedule
    (ticks.csv keeps the last tick's normal status), and the site says the run stopped after
    it, not at a tick with no schedule."""
    after = _stuck_summary(4, tmp_path)
    stuck, ticks = data.stuck_info(after), data.per_tick_info(after)
    assert stuck["tick"] == 4 and after["ticks_csv"][-1]["status"] in ("optimal", "time_limit")
    assert data.stuck_after_last_tick(stuck, ticks)
    reason = data.stuck_reason(stuck, 60.0, True)
    assert reason == "work left after the last tick (deadlines)"
    assert data.solver_short(after["solver"], ticks) == f"Stuck at tick 4: {reason}"
    text = data.stuck_sentence(after)
    assert text.startswith("Stuck after the last tick, 4 of 4: every tick had a schedule")
    assert "All 4 ticks were solved" in text and "before it" not in text
    assert "['w1']" in text                                  # workload ids, not indices

    # a tick inside the day with no schedule for the running workload: stuck at that tick
    midday = _stuck_summary(5, tmp_path)
    stuck, ticks = data.stuck_info(midday), data.per_tick_info(midday)
    assert stuck["tick"] == 5 and midday["ticks_csv"][-1]["status"] not in ("optimal",
                                                                            "time_limit")
    assert not data.stuck_after_last_tick(stuck, ticks)
    assert data.solver_short(midday["solver"], ticks) == \
        "Stuck at tick 5: no valid schedule (deadlines)"
    text = data.stuck_sentence(midday)
    assert "no valid schedule exists for it: running workload" in text
    assert "The 4 ticks before it were solved" in text


# -- Electricity and water ----------------------------------------------------------------

@needs_site_runs
def test_electricity_cost_is_kwh_times_the_price_and_water_cost_is_the_water_pumped_times_its_price():
    """A run's electricity cost is its kWh × ₱15.2489, per part and in all; its water pumped
    is the sum over plates and periods of the cold-plate flow × 5 min, priced at ₱0.11318/L
    (the guide's price × inlet flow), and it uses no water up. Read back as the site shows
    them: the run's table and the Chapter 6 table."""
    ref = BY_KEY[BASE]
    summary = data.load_summary(ref.path)
    used = data.electricity_water(summary, ref.path)
    assert list(used.index) == ["baseline", "optimized"]
    for v in used.index:
        for part in data.ELECTRICITY_PARTS:
            cost = used.at[v, "cost_" + part.removesuffix("_kWh") + "_php"]
            assert cost == pytest.approx(summary[v]["totals"][part] * 15.2489)
        flow = pd.read_csv(ref.path / v / "server_period.csv")["cp_flow_Lmin"].fillna(0.0)
        assert used.at[v, "water_pumped_L"] == pytest.approx(flow.sum() * 5)
        assert used.at[v, "water_used_L"] == 0
        assert used.at[v, "water_cost_php"] == pytest.approx(flow.sum() * 5 * 0.11318)
    # 6 servers, normal day (1.7.0, the MacBook re-run)
    assert round(used.at["baseline", "cost_E_total_php"], 2) == 763.04
    assert round(used.at["optimized", "cost_E_total_php"], 2) == 657.76
    assert round(used.at["baseline", "water_pumped_L"]) == 864
    assert round(used.at["optimized", "water_pumped_L"]) == 846
    row = data.chapter6_row(ref, summary)
    assert row["cost_php"] == pytest.approx(657.76, abs=0.005)
    assert (round(row["water_pumped_L"]), row["water_used_L"], round(row["water_cost_php"], 2)) \
        == (846, 0, 95.72)


@needs_site_runs
def test_section_6_6_puts_the_carbon_minimizing_schedule_beside_the_baseline_at_both_prices():
    """6.6: for each fleet and day, the Base's schedule (Test 6b) and the least-loaded
    baseline, each with its electricity cost (kWh × ₱15.2489), water cost (water pumped ×
    ₱0.11318) and carbon; what 6b saves is the baseline less 6b."""
    frame = data.tradeoff_frame(RUNS)
    from scheduler import experiments as ex
    assert list(dict.fromkeys(frame["configuration"])) == [c.label for c in ex.CONFIGURATIONS]
    assert frame.groupby("configuration").size().eq(2).all()
    six = frame[frame["configuration"] == "6 servers · normal day"].set_index("variant")
    summary = data.load_summary(BY_KEY[BASE].path)
    for v in ("baseline", "optimized"):
        assert six.at[v, "cost_php"] == pytest.approx(summary[v]["totals"]["E_total_kWh"] * 15.2489)
        assert six.at[v, "water_cost_php"] == pytest.approx(six.at[v, "water_pumped_L"] * 0.11318)
        assert six.at[v, "total_cost_php"] == pytest.approx(six.at[v, "cost_php"]
                                                            + six.at[v, "water_cost_php"])
        assert six.at[v, "carbon_kg"] == pytest.approx(summary[v]["totals"]["carbon_kg"])
    assert (round(six.at["baseline", "cost_php"], 2), round(six.at["optimized", "cost_php"], 2)) \
        == (763.04, 657.76)
    # no cold plate on 2 servers: no water pumped, no water cost
    two = frame[frame["configuration"] == "2 servers · normal day"]
    assert (two["water_cost_php"] == 0).all()
    saved = data.tradeoff_savings(frame).set_index("configuration")
    assert saved.at["6 servers · normal day", "cost_php_saved"] == pytest.approx(763.04 - 657.76,
                                                                                abs=0.01)
    assert (saved["carbon_kg_saved"] > 0).all()


def test_a_run_without_cold_plates_pumps_no_water():
    sp = pd.DataFrame({"s": [1, 1, 2], "cp_flow_Lmin": [np.nan] * 3})
    assert data.water_pumped_L(sp, [0, 0], 300.0) == 0.0
    assert data.water_pumped_L(pd.DataFrame(), None, 300.0) == 0.0


# -- round-robin baseline page ----------------------------------------------------------------

def test_a_baseline_only_run_never_stands_in_for_a_test():
    """The least-loaded baseline-only run has the Base's settings, but no optimized schedule:
    the Base stays the Base's run on every page."""
    infos = data.run_infos(RUNS)
    assert infos["servers6/baseline_least_loaded"].tests == ()
    assert infos["servers6/baseline_round_robin"].tests == ()
    assert data.catalogue(RUNS, infos)[("servers6", "base")][0].key == SERVERS6_BASE


def test_round_robin_page_reads_each_schedule_from_its_run():
    """Round-robin and least-loaded figures from their baseline-only runs, the Base's from its
    optimized schedule; each runtime is what that schedule took to make."""
    config = ex.configuration("servers6")
    frame = data.round_robin_frame(RUNS, config).set_index("schedule")
    assert list(frame.index) == ["round_robin", "least_loaded", "base"]
    rr = data.load_summary(BY_KEY["servers6/baseline_round_robin"].path)["baseline"]
    assert frame.at["round_robin", "carbon_kg"] == pytest.approx(rr["totals"]["carbon_kg"])
    assert frame.at["round_robin", "runtime_s"] == rr["build_time_s"] > 0
    # the least-loaded run's schedule is the one every Base run carries as its baseline
    base = data.load_summary(BY_KEY[SERVERS6_BASE].path)
    assert frame.at["least_loaded", "carbon_kg"] == pytest.approx(base["baseline"]["totals"]["carbon_kg"])
    assert frame.at["base", "carbon_kg"] == pytest.approx(base["optimized"]["totals"]["carbon_kg"])
    assert frame.at["base", "runtime_s"] == base["solver"]["solve_time_s"]
    assert (frame["n_unplaced"] == 0).all()
    for config in ex.CONFIGURATIONS:          # every fleet and day has both baselines and a Base
        assert data.round_robin_frame(RUNS, config).schedule.tolist() == \
            list(data.ROUND_ROBIN_SCHEDULES), config.key


def test_makespan_is_the_last_completion_counted_from_the_start_of_the_day(tmp_path):
    path = tmp_path / "schedule.csv"
    pd.DataFrame({"i": [1, 2, 3], "arrival": [2, 4, 5], "start": [2, 4, None],
                  "finish": [9, 13, None], "wait": [0, 0, None], "placed": [1, 1, 0]}
                 ).to_csv(path, index=False)
    times = data.schedule_times(path, 300.0)
    assert times["makespan_h"] == pytest.approx(1.0)      # period 13 starts 12 × 5 min in
    assert times["n_unplaced"] == 1
