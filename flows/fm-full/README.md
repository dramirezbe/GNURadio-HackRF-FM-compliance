# FM full screening flow (design stage)

[Repository guide](../../README.md) · [Design plan](../../odd/full/screening/2026-12-02_15-40_fm-full-design.md)

This flow will screen the FM band of Manizales (Caldas, Colombia) with one HackRF One: a PSD branch that
watches 20 MHz and detects stations, and an on-demand demodulation branch that measures deviation and plays the
audio. Power is in dBFS and uncalibrated; every result is for screening only.

**Status (2026-12-02):** designed and approved for implementation; no flow code yet. The plan (revision 3)
holds the architecture, the decisions, the live tests behind them and the task list.

## Contents

| Path | Purpose |
|---|---|
| `Full_DSP_Pipeline_legacy.md` | Earlier whiteboard design, kept as reference. The plan supersedes it. |
| `manizales_stations.json` | The 13 FM stations expected in Manizales (DANE 17001), taken from the ANE database. Used later for alerts. |
| `db_ANE/stations.db`, `db_ANE/stations.csv` | FM technical plan of the ANE (Appendix A, 2026): 2801 stations in Colombia. The database keeps its original Spanish table and column names. |
| `db_ANE/search_stations.py` | Read-only search by municipality, department or DANE code (standard library only). |

```bash
# from flows/fm-full/db_ANE/
uv run python search_stations.py --dane 17001
```
