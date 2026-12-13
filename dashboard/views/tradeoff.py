"""Section 6.6: the electricity cost that goes with the model's carbon-minimizing schedule. For
every fleet and day, the Base's schedule (Test 6b, carbon only) against the least-loaded
baseline: electricity and water, what each cost, and carbon (data.tradeoff_frame). Test 6a
(cost only) waits for the group to name the existing schedule that stands for it
(docs/adr/0005-section-6-6-cost-and-water.md)."""

from __future__ import annotations

import streamlit as st

from dashboard import charts, data, state
from scheduler import experiments as ex

TITLE = "Trade-off between electricity cost and carbon emissions"
SHORT_TITLE = "Cost and carbon"
ICON = ":material/payments:"
FORMATS = {"E_total_kWh": "%.2f", "cost_php": "₱%.2f", "water_pumped_L": "%.1f",
           "water_cost_php": "₱%.2f", "total_cost_php": "₱%.2f", "carbon_kg": "%.2f"}


def render() -> None:
    st.title(f"6.6 {TITLE}")
    st.markdown("*What electricity cost goes with the model's carbon-minimizing schedule?*")
    frame = state.tradeoff()
    if frame.empty:
        st.info("No Base run on the site yet.")
        return
    st.caption(
        "Test 6b is the Base: the model as it stands, minimizing carbon emissions. The "
        "baseline is the least-loaded schedule of the same day. Both keep the same workloads, "
        "arrivals, deadlines, servers, cooling, thermal limits, carbon intensity and prices. "
        f"Electricity at {ex.ELECTRICITY_PRICE_TEXT}. Water at {ex.WATER_PRICE_TEXT}, charged "
        "on the water pumped round the cold-plate loop over the day (the guide's price × "
        "cold-plate inlet flow); the 2-server fleet has no cold plate, so its water cost is "
        "₱0.")
    st.info("**Test 6a (cost only)** is to come: the group will name the existing schedule "
            "that stands for it.", icon=":material/schedule:")

    pal = state.pal()
    configs = list(dict.fromkeys(frame["configuration"]))
    by = {label: frame[frame["schedule"] == label].set_index("configuration")
          for label in data.TRADEOFF_SCHEDULES.values()}
    for key, title, fmt in (("total_cost_php", "Electricity and water cost (₱)", ",.2f"),
                            ("carbon_kg", "Carbon emissions (kg CO₂)", ",.2f")):
        st.subheader(title)
        series = {label: [d[key].get(c) for c in configs] for label, d in by.items()}
        state.chart(charts.grouped_bars(configs, series, pal, y_title=title, fmt=fmt),
                    key=f"tradeoff-{key}")

    st.subheader("Saved by Test 6b against the baseline")
    saved = data.tradeoff_savings(frame)
    headers = {"configuration": "Configuration",
               "cost_php_saved": "Electricity cost saved (₱)",
               "cost_php_saved_pct": "Electricity cost saved (%)",
               "total_cost_php_saved": "Electricity and water cost saved (₱)",
               "total_cost_php_saved_pct": "Electricity and water cost saved (%)",
               "carbon_kg_saved": "Carbon saved (kg CO₂)",
               "carbon_kg_saved_pct": "Carbon saved (%)"}
    st.dataframe(saved[list(headers)], hide_index=True, column_config={
        k: (st.column_config.TextColumn(h, pinned=True) if k == "configuration" else
            st.column_config.NumberColumn(h, format="%.1f %%" if k.endswith("_pct") else
                                          "₱%.2f" if "cost" in k else "%.2f"))
        for k, h in headers.items()})
    st.caption("With one electricity price all day, cost moves with the kWh used, so the "
               "schedule that cuts carbon also cuts the electricity bill by about the same "
               "share.")

    st.subheader("Every schedule")
    shown = frame[list(data.TRADEOFF_COLUMNS)]
    st.dataframe(shown, hide_index=True, column_config={
        k: (st.column_config.NumberColumn(h, format=FORMATS[k]) if k in FORMATS
            else st.column_config.TextColumn(h, pinned=k == "configuration"))
        for k, h in data.TRADEOFF_COLUMNS.items()})
    st.download_button("Download (CSV)",
                       shown.rename(columns=data.TRADEOFF_COLUMNS).to_csv(index=False)
                       .encode("utf-8-sig"),
                       file_name="section_6_6_cost_and_carbon.csv", mime="text/csv",
                       icon=":material/download:", key="dl-tradeoff")
