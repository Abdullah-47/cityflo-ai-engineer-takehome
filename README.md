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

Lateness is actual arrival minus scheduled departure plus applicable runtime. Invalid arrival timestamps and offsets other than `+05:30` are excluded. REC-114 is implemented as a conditional revised-timetable join for the 4xx series; this input slice contains zero matching revised rows, which the quality report makes explicit. A route is persistent late only if its weekly median is over five minutes and over five minutes on a majority of operating days. Separately, a route/day with at least ten trips over five minutes is an incident.
