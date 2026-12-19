# Pin map, UART link and antenna-switch truth table

Firmware is out of scope. This is the hardware contract the firmware has to meet. Generated values come from `hw/netlist.py`, the source of truth; if this file and the netlist disagree, the netlist is right.

## Rails

| net | source | loads | test point |
|---|---|---|---|
| VBUS | USB-C (5.1 k CC pull-downs, USBLC6 ESD) | AMS1117-ADJ, ME6211 | TP1 |
| +3V1 | AMS1117-ADJ, R3/R4 = 220/330 Ω → 3.14 V | ESP32-C3, LED, pull-ups | TP2 |
| +3V0_RF | ME6211C30 from VBUS, CE = NRF_PWR_EN | nRF52833, SKY13575, 4 × SKY13351 | TP3 |
| GND | | | TP4, TP5 |

The +3V0_RF LDO is enabled by default (R12 10 k pull-up to +3V1). The ESP32 drives IO7 low to power the whole radio section off.

## ESP32-C3-MINI-1 (U4)

| module pin | GPIO | net | direction | notes |
|---|---|---|---|---|
| 16 | IO10 | NRF_TXD | in | UART1 RX ← nRF TXD |
| 18 | IO4 | NRF_RXD | out | UART1 TX → nRF RXD |
| 20 | IO6 | NRF_CTS | out | UART1 RTS → nRF CTS (nRF may send only while low) |
| 19 | IO5 | NRF_BOOT | out | nRF P0.01, low during nRF reset = MCUboot serial recovery |
| 21 | IO7 | NRF_PWR_EN | out | ME6211 CE. Low = radio section off; this is the nRF reset |
| 5 | IO2 | ESP_LED_N | out | status LED D1, active low. Strapping pin: R6 holds it high at boot |
| 22 | IO8 | ESP_IO8 | — | strapping pin, R7 pull-up; unused |
| 23 | IO9 | ESP_BOOT | in | SW1 BOOT (low at reset = ROM download mode), R8 pull-up, TP19 |
| 8 | EN | ESP_EN | — | SW2 RESET, R5/C9 RC, TP18 |
| 26 / 27 | IO18 / IO19 | USB_DN / USB_DP | — | native USB-Serial-JTAG on the USB-C connector: flashing and console |
| 30 / 31 | RXD0 / TXD0 | ESP_U0RXD / ESP_U0TXD | — | UART0 boot log, TP9 / TP8 only |
| 6, 12, 13 | IO3, IO0, IO1 | — | — | unused (no-connect) |

## nRF52833-QDAA (U5), QFN-40

| pin | port | net | direction | notes |
|---|---|---|---|---|
| 5 | P0.05 | NRF_TXD | out | UARTE TX → ESP IO10 |
| 4 | P0.04 | NRF_RXD | in | UARTE RX ← ESP IO4 |
| 2 | P0.00 (XL1) | NRF_CTS | in | UARTE CTS ← ESP IO6. No 32 kHz crystal is fitted: use the internal LFRC |
| 3 | P0.01 (XL2) | NRF_BOOT | in | MCUboot serial-recovery pin, active low, enable the internal pull-up |
| 15 | P0.17 | SW_VC1 | out | DFEGPIO[0] → SKY13575 VC1 |
| 14 | P0.15 | SW_VC2 | out | DFEGPIO[1] → SKY13575 VC2 |
| 6 | P1.09 | SW_LEAF_A | out | DFEGPIO[2] → all four SKY13351 VCTL1 |
| 7 | P0.11 | SW_LEAF_B | out | DFEGPIO[3] → all four SKY13351 VCTL2 |
| 16 | P0.18/RESET | NRF_RESET | — | TP16 only. Pin reset works only if UICR PSELRESET is programmed |
| 19 / 20 | SWDIO / SWDCLK | NRF_SWDIO / NRF_SWDCLK | — | TP14 / TP15 (pogo or hand probe) |
| 24 | ANT | RF_ANT | — | π match C20/L1/C21/L2 → R16 (0 Ω, fitted) → switch tree; R17 (0 Ω, DNP) → J2 U.FL |
| 10 | VBUS | GND | — | USB unused |

Supply is external 3.0 V on VDD and VDDH together, DC/DC off (Nordic reference configuration 6).

## UART link (ESP32 UART1 ↔ nRF UARTE0)

- 1 000 000 baud, 8N1, 3.0 V logic. Both ends drive 3.0–3.14 V push-pull.
  - An ESP output high is at most 3.23 V. The nRF absolute maximum is VDD + 0.3 = 3.24 V at the lowest VDD (2.94 V). The margin is **10 mV**: do not raise +3V1.
- Flow control runs one way only. The ESP's RTS drives the nRF's CTS, so the nRF holds its IQ reports while the ESP is busy. There is no line back. The ESP must keep up with the nRF: use UART1 with a DMA/ring buffer of at least 4 kB.
- Payload estimate: one CTE report is at most 82 IQ pairs × 4 B + header, about 350 B. At 50 reports/s that is about 18 kB/s, roughly 18 % of the link.

### Reset and reflash of the nRF from the ESP32

1. Normal reset: IO7 low ≥ 10 ms, then IO7 high. This power-cycles +3V0_RF, so the switches reset as well.
2. Firmware update: IO5 low, then pulse IO7 low → high. The nRF boots into MCUboot serial recovery on its UART. Release IO5 once the bootloader answers, then upload with the MCUmgr/SMP serial protocol at the same UART settings.
3. Factory programming and recovery when MCUboot is missing: SWD through TP14/TP15/TP4 (GND), with the board powered from USB.

## Antenna switch truth table

Pattern value for the nRF `SWITCHPATTERN` register, with `PSEL.DFEGPIO[0..3]` = P0.17, P0.15, P1.09, P0.11 as above: value = VC1 + 2·VC2 + 4·LEAF_A + 8·LEAF_B.

Element positions are in the board frame, seen from the patch side (top copper), in mm from the array centre. The +y axis points to the N row. Ceiling-mounted, the patch side faces the floor.

| element | x | y | path | VC1 | VC2 | LEAF_A | LEAF_B | pattern | feed edge |
|---|---|---|---|---|---|---|---|---|---|
| NW | −61.4 | +61.4 | U8 (UL) OUT1 | 1 | 0 | 0 | 1 | 9 | −y |
| N | 0 | +61.4 | U7 (UR) OUT2 | 1 | 1 | 1 | 0 | 7 | −y |
| NE | +61.4 | +61.4 | U7 (UR) OUT1 | 1 | 1 | 0 | 1 | 11 | −y |
| E | +61.4 | 0 | U10 (LR) OUT2 | 0 | 0 | 1 | 0 | 4 | −y |
| SE | +61.4 | −61.4 | U10 (LR) OUT1 | 0 | 0 | 0 | 1 | 8 | +y |
| S | 0 | −61.4 | U9 (LL) OUT2 | 0 | 1 | 1 | 0 | 6 | +y |
| SW | −61.4 | −61.4 | U9 (LL) OUT1 | 0 | 1 | 0 | 1 | 10 | +y |
| W | −61.4 | 0 | U8 (UL) OUT2 | 1 | 0 | 1 | 0 | 5 | +y |

- All eight patches are linearly polarised along y. The four fed from the +y edge are rotated 180°, so their raw phase carries an extra π. The per-antenna calibration offset (`docs/bringup.md`) absorbs it; leave it out of the geometry model.
- All feed lines are 41.6 mm and all switch arms are 57.93 mm, so the electrical paths are nominally equal. Calibration still measures the residual phase.
- Switch timing (datasheets): SKY13575 400 ns typical / 500 ns maximum, SKY13351 100 ns. Both settle inside the 1 µs CTE switch slot, before the 1.125 µs sample point.
- Pattern order in `SWITCHPATTERN`: the first entry is the idle pattern outside the CTE, the second is the 8 µs reference period, and the switching sequence follows (nRF52833 product specification, DFE chapter). Any element works for idle and reference; E (pattern 4) is a reasonable default.
