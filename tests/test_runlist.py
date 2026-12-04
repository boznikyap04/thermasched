"""tools/runlist.py: the 45 per-tick runs of the six- and the ten-server fleet (docs/PLAN.md §3)."""

from __future__ import annotations

import json

import pytest

from scheduler.experiments import TEST_BY_ID, configuration_of, identify, switches_for
from scheduler.run import parse_args
from scheduler.types import RunSettings
from tools import runlist

RUNS = runlist.runs()
RUNS10 = runlist.runs("servers10")
# Settings that name or limit a run but never change which test it is.
NOT_A_SWITCH = {"run_name", "time_limit_s", "mip_rel_gap"}


def _per_tick_supported() -> bool:
    try:
        parse_args(["--per-tick"])
    except SystemExit:
        return False
    return True


FIRST_BATCH = {"base", "s1_t1_zones", "s1_t2_same_zone", "s1_t3_one_zone", "s2_t1_crac",
               "s2_t2_cold_plate"}
DAYS = {"servers6_light", "servers6", "servers6_heavy"}


def test_forty_five_runs_with_unique_ids():
    assert len(RUNS) == 45
    assert len({r["id"] for r in RUNS}) == 45
    assert len({(r["scenario"], r["run_name"]) for r in RUNS}) == 45
    assert {r["configuration"] for r in RUNS} == DAYS
    assert {r["run_name"] for r in RUNS} == FIRST_BATCH | {
        "s3_t1_hmin_high", "s3_t2_hmin_med", "s3_t3_hmin_low", "s4_t1_no_moves", "s4_t2_blind",
        "s4_t3a_ci_flat", "s4_t3b_ci_swing", "s5_t1_no_wait", "s5_t2_no_dpf"}
    assert runlist.TIMING_RUN in {r["id"] for r in RUNS}


def test_ten_server_fleet_has_the_same_forty_five_tests():
    assert len(RUNS10) == 45 and len({r["id"] for r in RUNS10}) == 45
    assert {r["configuration"] for r in RUNS10} == {"servers10_light", "servers10",
                                                     "servers10_heavy"}
    assert [(r["run_name"], r["level"]) for r in RUNS10] == \
        [(r["run_name"], r["level"]) for r in RUNS]
    swing = [r for r in RUNS10 if r["run_name"] == "s4_t3b_ci_swing"]
    assert [r["scenario"] for r in swing] == ["servers10_light_swing", "servers10_swing",
                                              "servers10_heavy_swing"]
    zones = next(r for r in RUNS10 if r["id"] == "servers10__s1_t1_zones")["args"]
    assert zones[zones.index("--zone-map") + 1] == "1,1,1,2,2,2,2,2,2,2"
    assert runlist.timing_run("servers10") in {r["id"] for r in RUNS10}


def test_first_batch_is_sections_6_1_and_6_2():
    first = runlist.runs(sections=("6.1", "6.2"))
    assert len(first) == 18 and {r["run_name"] for r in first} == FIRST_BATCH
    assert [r["id"] for r in first] == [r["id"] for r in RUNS[:18]]


def test_carbon_tests_run_flat_or_on_the_swing_twin():
    by = {(r["configuration"], r["run_name"]): r for r in RUNS}
    for day in DAYS:
        flat, swing = by[(day, "s4_t3a_ci_flat")], by[(day, "s4_t3b_ci_swing")]
        assert flat["scenario"] == day and "--ci-flat" in flat["args"]
        assert swing["scenario"] == f"{day}_swing" and "--ci-flat" not in swing["args"]
    assert all(r["scenario"] == r["configuration"] for r in RUNS
               if r["run_name"] != "s4_t3b_ci_swing")


@pytest.mark.parametrize("r", RUNS + RUNS10, ids=[r["id"] for r in RUNS + RUNS10])
def test_args_reproduce_the_batch_notebook(r):
    """The usual flags parse, and give the settings the batch notebook builds for the same
    test (RunSettings with the test's switches); the run is recognized as that test."""
    settings, a = parse_args(r["args"])
    assert (settings.scenario, settings.run_name) == (r["scenario"], r["run_name"])
    assert a.results_dir == "results"
    config, implied = configuration_of(r["scenario"])
    assert config.key == r["configuration"]
    test = TEST_BY_ID[r["run_name"]]
    # as the batch notebook sets it: a flat profile is ci_flat, the swing is the scenario
    switches = {k: v for k, v in switches_for(test, config).items() if k not in implied}
    if switches.pop("ci_amplitude", None) == 0:
        switches["ci_flat"] = True
    notebook = RunSettings(scenario=r["scenario"], **switches)
    got = {k: v for k, v in settings.as_dict().items() if k not in NOT_A_SWITCH}
    want = {k: v for k, v in notebook.as_dict().items() if k not in NOT_A_SWITCH}
    assert got == want
    assert test in identify(settings.as_dict(), r["scenario"])[1]


@pytest.mark.skipif(not _per_tick_supported(), reason="scheduler.run has no --per-tick yet")
@pytest.mark.parametrize("r", RUNS + RUNS10, ids=[r["id"] for r in RUNS + RUNS10])
def test_full_argv_parses_with_per_tick(r):
    settings, _ = parse_args(r["args"] + r["per_tick_args"])
    assert (settings.scenario, settings.run_name) == (r["scenario"], r["run_name"])


def test_matrix_and_selection(capsys):
    assert runlist.main(["--format", "matrix", "--only", runlist.TIMING_RUN,
                         "--results-dir", "_ci/results", "--tick-time-limit", "60"]) == 0
    (entry,) = json.loads(capsys.readouterr().out)["include"]
    assert entry["id"] == runlist.TIMING_RUN
    argv = json.loads(entry["argv"])
    assert argv[:4] == ["--scenario", "servers6_heavy", "--run-name", "base"]
    assert argv[argv.index("--results-dir") + 1] == "_ci/results"
    assert argv[argv.index("--tick-time-limit") + 1] == "60"
    assert argv[argv.index("--wall-time-limit") + 1] == "19800"
    assert runlist.main(["--format", "matrix", "--timing"]) == 0
    timing = json.loads(capsys.readouterr().out)["include"]
    assert [e["id"] for e in timing] == [runlist.TIMING_RUN]
    assert runlist.main(["--format", "matrix", "--fleet", "servers10", "--timing"]) == 0
    timing = json.loads(capsys.readouterr().out)["include"]
    assert [e["id"] for e in timing] == ["servers10_heavy__base"]
    assert runlist.main(["--format", "matrix", "--fleet", "servers10"]) == 0
    assert len(json.loads(capsys.readouterr().out)["include"]) == 45
    with pytest.raises(SystemExit):
        runlist.main(["--only", "servers6__nope"])


SIX_NEW = ["servers6_light__s5_t1_no_wait", "servers6__s5_t1_no_wait",
           "servers6_heavy__s5_t1_no_wait", "servers6_light__s5_t2_no_dpf",
           "servers6__s5_t2_no_dpf", "servers6_heavy__s5_t2_no_dpf"]


def test_section_6_5_adds_six_runs_that_start_on_their_own(capsys):
    new = [r for r in RUNS if r["section"] == "6.5"]
    assert [r["id"] for r in new] == SIX_NEW and RUNS[-6:] == new
    assert [r["tag"] for r in new] == ["Model A"] * 3 + ["Model B"] * 3
    for r in new:
        flags = [a for a in r["args"] if a in ("--start-at-arrival", "--no-planner-dpf")]
        assert flags == (["--start-at-arrival", "--no-planner-dpf"] if "no_wait" in r["id"]
                         else ["--no-planner-dpf"])
        st, _ = parse_args(r["args"] + r["per_tick_args"])
        st.validate()                                # planner_dpf off needs --per-tick
    # the workflow's runs input goes to --only
    assert runlist.main(["--format", "matrix", "--only", " ".join(SIX_NEW)]) == 0
    assert [e["id"] for e in json.loads(capsys.readouterr().out)["include"]] == SIX_NEW
    assert len(runlist.runs(sections=("6.5",))) == 9            # with 6.5's Base


def test_cold_plates_are_on_in_every_run():
    for r in RUNS + RUNS10:
        assert "--no-cold-plates" not in r["args"] and parse_args(r["args"])[0].cold_plates
    assert runlist.switch_args({"cold_plates": False}) == ["--no-cold-plates"]


def test_unknown_switch_is_an_error():
    with pytest.raises(ValueError):
        runlist.switch_args({"ci_amplitude": 0.5})


def test_model_size_runs_solve_each_setup_three_times():
    """6.7: seven setups (the Base counted once) on the six-server normal day, each solved
    three times; every solve parses, keeps its repeat and is recognized as its setup."""
    scale = runlist.scale_runs()
    assert len(scale) == 21 and len({r["id"] for r in scale}) == 21
    assert {r["scenario"] for r in scale} == {"servers6"}
    assert [r["repeat"] for r in scale] == [1] * 7 + [2] * 7 + [3] * 7
    for r in scale:
        settings, _ = parse_args(r["args"] + r["per_tick_args"])
        assert settings.repeat == r["repeat"] and settings.run_name == r["run_name"]
        test = r["run_name"].split("_r")[0] if r["repeat"] > 1 else r["run_name"]
        assert [t.id for t in identify(settings.as_dict(), "servers6")[1]] == [test]
    h6 = next(r for r in scale if r["id"] == "servers6__s7d_h6_r2")["args"]
    assert h6[h6.index("--horizon-h") + 1] == "6" and h6[h6.index("--repeat") + 1] == "2"


def test_two_server_fleet_solves_each_setup_once():
    """No cold plate on 2 servers, so no 6.2; regrouping by tier is already one zone, so
    6.1 Test 1's run is also Test 3's."""
    two = runlist.runs("servers2")
    assert len(two) == 36 and len({r["id"] for r in two}) == 36
    names = {r["run_name"] for r in two}
    assert not names & {"s2_t1_crac", "s2_t2_cold_plate", "s1_t3_one_zone"}
    run = next(r for r in two if r["id"] == "servers2__s1_t1_zones")
    assert [t.id for t in identify(parse_args(run["args"])[0].as_dict(), "servers2")[1]] == \
        ["s1_t1_zones", "s1_t3_one_zone"]


def test_macbook_batch_leaves_out_the_runs_on_the_site():
    """The 1.8.0 batch: the 2-server runs, timing run first, then 6.7 without the first solve
    of the Base and of 6.1 Test 3, which are the 1.7.0 runs."""
    from tools import macbook_rerun
    batch = macbook_rerun.release_runs()
    ids = [r["id"] for r in batch]
    assert len(ids) == 55 == len(set(ids)) and ids[0] == "servers2__base"
    assert "servers6__base" not in ids and "servers6__s1_t3_one_zone" not in ids
    assert {"servers6__base_r2", "servers6__base_r3", "servers6__s7d_h18_r3"} <= set(ids)
