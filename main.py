"""Cityflo route-lateness MCP server.

Run with: PYTHONPATH=.vendor python main.py
The server is deliberately read-only and returns aggregate operational evidence only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / ".vendor"))

import pandas as pd
from mcp.server.mcpserver import MCPServer

ROOT = Path(__file__).parent
TRIPS = ROOT / "data" / "trips.csv"
SCHEDULE = ROOT / "data" / "schedule_v2.csv"

# A rider is materially late after 5 minutes. Persistent service failure needs
# both a weekly majority and a majority of operating days, not one bad incident.
MATERIAL_LATE_MINUTES = 5
PERSISTENT_DAY_MEDIAN_MINUTES = 5


def _data() -> tuple[pd.DataFrame, dict[str, object]]:
    trips = pd.read_csv(TRIPS)
    trips["scheduled_departure"] = pd.to_datetime(trips["scheduled_departure"], errors="coerce")
    trips["actual_arrival"] = pd.to_datetime(trips["actual_arrival"], errors="coerce")
    timetable = pd.read_csv(SCHEDULE)
    timetable["effective_date"] = pd.to_datetime(timetable["effective_date"])
    trips = trips.merge(timetable[["route", "revised_runtime_min", "effective_date"]], on="route", how="left")

    # REC-114: apply v2 only where both its route entry and the 4xx series apply.
    # The export contains only the last two digits, so 4xx membership cannot
    # be inferred. Withhold revisions until an authoritative mapping exists.
    revised = pd.Series(False, index=trips.index)
    trips["runtime_min"] = trips["scheduled_runtime_min"]
    trips.loc[revised, "runtime_min"] = trips.loc[revised, "revised_runtime_min"]
    trips["lateness_min"] = (
        trips["actual_arrival"]
        - (trips["scheduled_departure"] + pd.to_timedelta(trips["runtime_min"], unit="min"))
    ).dt.total_seconds() / 60

    valid = trips[
        trips["actual_arrival"].notna()
        & trips["scheduled_departure"].notna()
        & trips["tz_offset"].eq("+05:30")
        & trips["actual_arrival"].ge(trips["scheduled_departure"])
    ].copy()
    valid["service_date"] = valid["scheduled_departure"].dt.strftime("%Y-%m-%d")
    quality = {
        "input_rows": int(len(trips)),
        "valid_rows": int(len(valid)),
        "excluded_rows": int(len(trips) - len(valid)),
        "unparseable_arrival_rows": int(trips["actual_arrival"].isna().sum()),
        "unexpected_timezone_rows": int(trips["tz_offset"].ne("+05:30").sum()),
        "arrival_before_departure_rows": int((trips["actual_arrival"] < trips["scheduled_departure"]).sum()),
        "rec_114_revised_rows": int(revised.sum()),
        "rec_114_status": "Withheld: vehicle class hundreds digit is unavailable; results are provisional pending an authoritative 4xx mapping.",
        "exclusion_rule": "Exclude unparseable timestamps, non-IST offsets and arrivals before scheduled departure; preserve valid incident delays. Counts may overlap.",
    }
    return valid, quality


def _summary() -> tuple[pd.DataFrame, dict[str, object]]:
    data, quality = _data()
    weekly = data.groupby("route").agg(
        trips=("trip_id", "size"),
        median_lateness_min=("lateness_min", "median"),
        mean_lateness_min=("lateness_min", "mean"),
        p90_lateness_min=("lateness_min", lambda x: x.quantile(0.9)),
        material_late_trips=("lateness_min", lambda x: int((x > MATERIAL_LATE_MINUTES).sum())),
        total_positive_delay_min=("lateness_min", lambda x: x.clip(lower=0).sum()),
        max_lateness_min=("lateness_min", "max"),
    )
    daily = data.groupby(["route", "service_date"]).agg(
        daily_median_lateness_min=("lateness_min", "median"),
        daily_material_late_trips=("lateness_min", lambda x: int((x > MATERIAL_LATE_MINUTES).sum())),
    )
    persistent_days = daily["daily_median_lateness_min"].gt(PERSISTENT_DAY_MEDIAN_MINUTES).groupby("route").sum()
    weekly["days_over_5_min_median"] = persistent_days.reindex(weekly.index, fill_value=0).astype(int)
    weekly["operating_days"] = daily.groupby(level=0).size().reindex(weekly.index).astype(int)
    weekly["persistent_late"] = (
        weekly["median_lateness_min"].gt(PERSISTENT_DAY_MEDIAN_MINUTES)
        & weekly["days_over_5_min_median"].ge((weekly["operating_days"] / 2).apply(int) + 1)
    )
    # An incident is real when >= 10 valid trips on a route/day are materially late.
    incident_days = daily[daily["daily_material_late_trips"].ge(10)].groupby(level=0).size()
    weekly["incident_days"] = incident_days.reindex(weekly.index, fill_value=0).astype(int)
    weekly["verdict"] = "ON_TIME"
    weekly.loc[weekly["incident_days"].gt(0), "verdict"] = "INCIDENT_LATE"
    weekly.loc[weekly["persistent_late"], "verdict"] = "PERSISTENT_LATE"
    weekly["worst_rank"] = weekly["total_positive_delay_min"].rank(method="first", ascending=False).astype(int)
    weekly["positive_delay_per_trip_min"] = weekly["total_positive_delay_min"] / weekly["trips"]
    return weekly.sort_values("worst_rank"), quality


server = MCPServer("cityflo-route-lateness")


@server.tool()
def weekly_verdicts() -> str:
    """Return a complete, privacy-safe route verdict table and worst-three ranking."""
    summary, quality = _summary()
    columns = ["worst_rank", "verdict", "trips", "median_lateness_min", "p90_lateness_min", "material_late_trips", "total_positive_delay_min", "positive_delay_per_trip_min", "days_over_5_min_median", "incident_days"]
    records = summary.reset_index()[["route", *columns]].round(1).to_dict(orient="records")
    return json.dumps({
        "method": "Lateness = actual arrival - (scheduled departure + applicable runtime). Worst-three ranks valid-route total positive delay; verdict separates persistent from incident lateness.",
        "worst_three": records[:3], "route_verdicts": records, "data_quality": quality,
    }, indent=2)


@server.tool()
def route_evidence(route: str) -> str:
    """Return audit-ready aggregate and trip-id evidence for one route, e.g. R-14."""
    data, _ = _data()
    rows = data[data["route"].eq(route.upper())].copy()
    if rows.empty:
        return json.dumps({"error": "Route not found or has no valid rows."})
    daily = rows.groupby("service_date").agg(
        trips=("trip_id", "size"), median_lateness_min=("lateness_min", "median"),
        p90_lateness_min=("lateness_min", lambda x: x.quantile(0.9)),
        material_late_trips=("lateness_min", lambda x: int((x > MATERIAL_LATE_MINUTES).sum())),
        total_positive_delay_min=("lateness_min", lambda x: x.clip(lower=0).sum()),
    ).reset_index().round(1)
    material = rows[rows["lateness_min"].gt(MATERIAL_LATE_MINUTES)].sort_values("lateness_min", ascending=False)
    return json.dumps({
        "route": route.upper(), "daily": daily.to_dict(orient="records"),
        "material_late_trip_ids": material[["trip_id", "service_date", "lateness_min"]].round(1).to_dict(orient="records"),
    }, indent=2)


@server.tool()
def data_quality_report() -> str:
    """Explain exclusions and REC-114 application; no rider data is exposed."""
    _, quality = _summary()
    return json.dumps(quality, indent=2)


if __name__ == "__main__":
    server.run(transport="stdio")
