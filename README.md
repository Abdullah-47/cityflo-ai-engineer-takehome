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

Lateness is actual arrival minus (scheduled departure plus applicable runtime). Invalid timestamps, offsets other than `+05:30`, and arrivals before scheduled departure are excluded. REC-114 is implemented as a conditional revised-timetable join for series 04; this input slice contains zero matching revised rows. The guide says the field stores the last two digits of the vehicle class, but does not establish whether 04 unambiguously identifies all 4xx vehicles: confirm the mapping with ops. A route is persistent late only if its weekly median is over five minutes and over five minutes on a majority of operating days. Separately, a route/day with at least ten trips over five minutes is an incident.
