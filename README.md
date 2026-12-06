# Cityflo route-lateness MCP server

## Run

```powershell
python -m pip install --target .vendor -r requirements.txt
$env:PYTHONPATH = ".vendor"
python main.py
```

The server exposes three read-only tools: `weekly_verdicts`, `route_evidence`, and `data_quality_report`.
It never reads or returns rider phone numbers or complaint text. `drive_tools.py` is an MCP stdio client that demonstrates an end-to-end tool-driven review.

## Method

Lateness is actual arrival minus (scheduled departure plus applicable runtime). Invalid timestamps, offsets other than `+05:30`, and arrivals before scheduled departure are excluded. REC-114 revisions are withheld because the last two digits of vehicle class do not identify 4xx membership. Results are provisional until Ops supplies a mapping and the revised timetable can be applied. A route is persistent late only if its weekly median is over five minutes and over five minutes on a majority of operating days. Separately, a route/day with at least ten trips over five minutes is an incident.
