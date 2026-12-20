# Design effort and API cost

This records the time and cost of the Claude Code session that produced this design: the notebook, the openEMS sims, the schematic, the PCB, the case and the docs. It covers the session from 2026-12-19 12:30 UTC to 2026-12-20 10:32 UTC. The analysis that produced this file is not included.

## Totals and breakdown

|   | Active time | of which tool time | Total tokens | API calls | API-price estimate |
| - | ----------- | ------------------ | ------------ | --------- | ------------------ |
| **Total** | **9h 06m** | **6h 49m** | **229.3 M** | **542** | **≈ $82** |
| EMag sims (openEMS) | 5h 37m | 5h 24m | 46.5 M | 110 | $11.95 |
| Other design calcs (notebook, switch options, cost model) | 0h 14m | 0h 02m | 15.6 M | 45 | $6.02 |
| Schematic (netlist, symbols, generator, multi-page redraw) | 0h 38m | 0h 08m | 44.4 M | 78 | $20.28 |
| PCB layout (placement, RF copper, routing, DRC, exports) | 1h 31m | 0h 38m | 84.3 M | 168 | $26.52 |
| Case (CadQuery, fit check) | 0h 05m | 0h 03m | 3.0 M | 7 | $1.08 |
| Part research (datasheets, JLC prices, 5 Haiku sub-agents) | 0h 33m | 0h 16m | 21.9 M | 80 | $7.28 |
| Toolchain setup (openEMS build, KiCad, Python environment) | 0h 23m | 0h 14m | 7.8 M | 40 | $3.16 |
| Docs and bring-up (pinout, bring-up checklist, review cleanup) | 0h 03m | 0h 00m | 5.8 M | 13 | $4.84 |
| Context compaction (one summary call, not split by category) | n/a | n/a | ~2 M | 1 | ~$0.80 |

## What is counted

- **Active time** is the session's wall-clock time minus time spent waiting for the user.
  - The session lasted 22h 01m. 12h 55m of that was waiting for the user: overnight, the step-2 check-in, and the gaps before each later request.
  - Each gap that ended in a user message or command counts as waiting.
- **Tool time** is the union of tool-execution intervals: shell commands, file operations, builds, DRC runs. It also includes idle time spent waiting for background openEMS runs to finish. That is why the EMag sims row is mostly tool time but cheap in tokens.
- **Tokens** are input, output, cache-read and cache-write tokens summed over every API call, sub-agents included.

## Prices (Claude API list rates, per million tokens)

| model | input | output | cache read | cache write 5 min | cache write 1 h |
|---|---|---|---|---|---|
| Claude Opus 5.5 (main agent) | $4.00 | $20.00 | $0.20 | $5.00 | $8.00 |
| Claude Haiku 5.5 (5 web-reading sub-agents) | $0.10 | $0.50 | $0.01 | $0.125 | $0.20 |

The main agent used 1-hour prompt caching throughout.

## Where the money went

| component | tokens | cost | share |
|---|---|---|---|
| cache reads | 225.9 M | $45 | 55 % |
| output (incl. thinking) | 0.93 M | $19 | 23 % |
| cache writes (1 h TTL) | 2.5 M | $18 | 22 % |
| uncached input | ~1 k | < $0.01 | 0 % |

- **Cache reads dominate** because the context grew to about 900k tokens before it was compacted, and it was re-read on every call.
- **Largest single items:**
  - the multi-page schematic redraw: about $12.60, 46 calls
  - DRC fixing on the PCB after the context compaction: about $9.50, 87 calls
- **Sub-agents** (Haiku 5.5, reading datasheets and JLC pages) cost about $0.11 in total.

## Method and accuracy

- **Source:** the session transcript in the Claude Code project log. It holds one usage record per API call, with timestamps for every message and tool result.
- **Calls:** each call is counted once by its request ID, and its cost is computed from its own usage record.
- **Categories:** each call is assigned to the project phase it fell in. Phases are bracketed by the git commits:
  - step 1 notebook
  - step 2 sims
  - decisions
  - schematic + PCB
  - exports
  - case
  - bring-up
  - next-day cleanup
  - schematic redraw

  Inside phases that mixed work (e.g. schematic vs. PCB), the files and commands a call touched decide. The split is approximate to within a few minutes per category; the totals are exact.
- **Cross-check:** up to the harness's last cost record (2026-12-20 08:46 UTC) this method gives $68.53. The harness's own tracker gives $69.32. The difference is the compaction summary call, which isn't logged as a normal call; it is listed as its own row above.
