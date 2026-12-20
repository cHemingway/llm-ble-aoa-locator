# Design effort and API cost

Across four revisions, the estimated active time was **1h 26m 28s**, including **49m 32s** of identifiable tool activity. The [workbook](audit/Orbit-usage.xlsx) models a **$24.17** API replay. Actual API calls, billable tokens and charges are unknown.

## Breakdown by task

The revision columns count tokens in new or changed source and documentation lines. The last column divides the $24.17 scenario in proportion to those counts. It gives a rough allocation, especially for tasks with many experiments or few saved edits.

| Task | 01 | 01B | 02 | 03 | Changed tokens | Logged tool time | Scenario share (USD) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Antenna simulations and RF | 7,145 | 14,775 | 5,959 | 1,816 | 29,695 | 46m 22s | $7.42 |
| Other design calculations | 4,973 | 0 | 922 | 149 | 6,044 | — | $1.51 |
| Schematic | 1,856 | 6,480 | 1,869 | 99 | 10,304 | — | $2.58 |
| PCB layout and fabrication | 7,232 | 381 | 4,631 | 2,132 | 14,376 | 47s | $3.59 |
| Enclosure | 2,573 | 0 | 2,748 | 659 | 5,980 | 4m 23s | $1.49 |
| Firmware and host software | 3,334 | 0 | 1,038 | 2,873 | 7,245 | — | $1.81 |
| Integration and documentation | 9,152 | 909 | 5,949 | 7,069 | 23,079 | — | $5.77 |
| **Total** | **36,265** | **22,545** | **23,116** | **14,797** | **96,723** | **49m 32s** | **$24.17** |

A dash means no separate timer was recorded. The PCB timers cover STEP exports and renders, and the enclosure timers cover Blender renders. The 47 seconds exclude placement, routing and DRC fixes. Active time can be reconstructed by revision only.

The [file breakdown](audit/source.csv) groups the Marimo notebook and cost model under calculations, the schematic generator and ERC script under schematic, and the board generators, routing and selector checks under PCB. Integration includes architecture decisions, drawings, shared verification and bring-up guides. Research and toolchain setup were not separately timed.

## Breakdown by design stage

| Revision | Estimated active time | Logged tool time | openEMS runs | Scenario share (USD) |
|---|---:|---:|---:|---:|
| 01 · Four-element prototype | 31m 05s | 7m 45s | 23 | $9.06 |
| 01B · Eight-element study and schematic redraw | 20m 23s | 19m 08s | 38 | $5.63 |
| 02 · Integrated eight-element PCB | 19m 22s | 11m 15s | 10 | $5.78 |
| 03 · 1.6 mm PCB, regulator and LiteVNA tuning | 15m 37s | 11m 25s | 12 | $3.70 |
| **Total** | **1h 26m 28s** | **49m 32s** | **83** | **$24.17** |

## How to read the estimates

- **Time.** Six [activity windows](audit/windows.csv) exclude gaps over five minutes between file writes. Short waits can remain and work without file writes can be missed. The [103 timers](audit/timers.csv) include 83 openEMS solves, 11 KiCad operations and 9 Blender renders. Parallel solves totalled 75m 43s and occupied 46m 22s of elapsed time. Each row counts overlaps once within that row. The [project total](audit/summary.csv) also removes overlaps across tasks. Totals use unrounded durations.
- **Tokens.** The audit used `o200k_base` on inserted and replaced lines between successive releases. A zero means no counted changes in that category. The [Opus report](../../opus5.5/docs/effort-and-cost.md) uses per-call session logs, so its token counts and cost estimates have a different basis.
- **Cost.** The replay assumes 200 requests averaging 50,000 input tokens, 95% cache reuse and 193,446 output tokens (twice the changed text). At the [GPT-6 Astra reference rates](https://developers.openai.com/api/docs/pricing/) used in the audit (USD 10 per million new input tokens, 1 per million cached and 50 per million output), the replay costs USD 5.00 for new input, 9.50 for cached input and 9.67 for output. The actual model variant and cache usage were unavailable. Both tables divide the same $24.17 total.

Run `python3 docs/audit/workbook.py` from `astra6.3/` with XlsxWriter to rebuild the workbook from the CSVs. The [measurement script](audit/measure.py) requires the historical workspace, release archives, temporary render paths and original timestamps. A fresh clone cannot reproduce those measurements.
