# Design effort and API cost

The [editable workbook](audit/Orbit-usage.xlsx) covers the original four design releases. This directory contains the latest design, Orbit 03.

| Revision | Estimated active time | Logged tool coverage | Changed source and documentation tokens |
|---|---:|---:|---:|
| 01 | 31m 05s | 7m 45s | 36,265 |
| 01B | 20m 23s | 19m 08s | 22,545 |
| 02 | 19m 22s | 11m 15s | 23,116 |
| 03 | 15m 37s | 11m 25s | 14,797 |
| Total | 1h 26m 28s | 49m 32s | 96,723 |

[Activity windows](audit/windows.csv) exclude gaps longer than five minutes between file writes. [Tool timers](audit/timers.csv) cover 83 openEMS runs, KiCad exports and renders, and Blender renders. Overlapping intervals count once for elapsed time. Individual solves sum to 75m 43s and cover about 46m 22s of elapsed time. The [summary](audit/summary.csv) also groups work by discipline.

[Text counts](audit/source.csv) measure inserted and replaced lines in successive snapshots with o200k_base. The actual API request count, cache use and total token usage were unavailable. At [OpenAI standard short-context pricing](https://developers.openai.com/api/docs/pricing/) of USD 10 per million new input tokens, 1 per million cached and 50 per million output for GPT-6 Astra, a hypothetical replay costs USD 24.17 assuming 200 requests, 50,000 input tokens each, 95% cache reuse and 193,446 output tokens. This is an illustrative scenario. The model variant and bill are unknown.

Run `python3 docs/audit/workbook.py` with XlsxWriter to rebuild the workbook from the archived CSVs. The original measurement script requires the historical workspace, release archives, temporary render paths and original timestamps. A fresh Git clone cannot reproduce the timing evidence.
