"""Single source of truth for the AoA locator electronics.

Every part, its symbol, footprint, LCSC code and pin-to-net map lives here.
gen_sch.py turns it into the KiCad schematic, gen_pcb.py into the board,
and the BOM / pin map / switch truth table are derived from it.

Board: single 2-layer 1.6 mm FR4 board, nRF52833-QDAA AoA radio, 8 patches,
2-level antenna switch (SKY13575 SP4T root -> 4x SKY13351 SPDT leaves),
ESP32-C3-MINI-1 WiFi backhaul, USB-C 5 V in.

Rails
  VBUS     5 V from USB-C
  +3V1     main rail, AMS1117-ADJ set to 3.14 V (ESP32-C3, LED)
  +3V0_RF  ME6211C30 from VBUS: nRF52833 and both switch types. Kept separate so
           ESP32 WiFi TX bursts do not modulate the radio supply; 3.0 V also
           keeps the SKY13575 control inputs inside 2.5-3.3 V.
ESP32 -> nRF lines are direct: worst case 3.23 V drive vs the nRF limit VDD+0.3 = 3.24 V at VDD 2.94 V.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# --------------------------------------------------------------------------- libraries
FP_R = "Resistor_SMD:R_0402_1005Metric"
FP_C = "Capacitor_SMD:C_0402_1005Metric"
FP_C0603 = "Capacitor_SMD:C_0603_1608Metric"
FP_L = "Inductor_SMD:L_0402_1005Metric"
FP_LED = "LED_SMD:LED_0603_1608Metric"
FP_TP = "TestPoint:TestPoint_Pad_D1.0mm"
JLC = "aoa_jlc"   # project library imported from LCSC/EasyEDA with easyeda2kicad (hw/lib)


@dataclass
class Part:
    ref: str
    symbol: str                 # lib_id
    footprint: str
    value: str
    pins: dict                  # pin number -> net name ("" = no connect)
    lcsc: str = ""              # LCSC part number for every assembled SMD part
    dnp: bool = False
    in_bom: bool = True
    block: str = ""
    note: str = ""
    fields: dict = field(default_factory=dict)


PARTS: list[Part] = []


def add(*a, **k):
    p = Part(*a, **k)
    assert all(q.ref != p.ref for q in PARTS), p.ref
    PARTS.append(p)
    return p


# passives -------------------------------------------------------------------
CAP = {  # value -> (LCSC, footprint)
    "10pF": ("C32949", FP_C), "12pF": ("C1547", FP_C), "100pF": ("C1546", FP_C),
    "1.0pF": ("C1550", FP_C), "1.2pF": ("C1551", FP_C), "820pF": ("C107031", FP_C),
    "100nF": ("C1525", FP_C), "1uF": ("C52923", FP_C), "4.7uF": ("C19666", FP_C0603),
    "10uF": ("C19702", FP_C0603),
}
RES = {"0R": "C17168", "120R": "C25079", "220R": "C25091", "330R": "C25104", "470R": "C25117",
       "1k": "C11702", "5.1k": "C25905", "10k": "C25744"}
IND = {"4.7nH": "C86065", "2.2nH": "C86061"}   # Murata LQG15HS, 0402


def C(ref, value, n1, n2, block, dnp=False, note=""):
    lc, fp = CAP[value]
    return add(ref, "Device:C", fp, value, {"1": n1, "2": n2}, lc, dnp=dnp, block=block, note=note)


def R(ref, value, n1, n2, block, dnp=False, note=""):
    return add(ref, "Device:R", FP_R, value.replace("R", "\u03a9") if value.endswith("R") else value,
               {"1": n1, "2": n2}, RES[value], dnp=dnp, block=block, note=note)


def L(ref, value, n1, n2, block, note=""):
    return add(ref, "Device:L", FP_L, value, {"1": n1, "2": n2}, IND[value], block=block, note=note)


def TP(ref, net, block):
    return add(ref, "Connector:TestPoint", FP_TP, net, {"1": net}, in_bom=False, block=block)


GND = "GND"

# --------------------------------------------------------------------------- USB / power
B = "Power"
add("J1", f"{JLC}:TYPE-C-31-M-12", f"{JLC}:USB-C_SMD-TYPE-C-31-M-12_1", "USB-C 16P",
    {"A4B9": "VBUS", "B4A9": "VBUS", "A1B12": GND, "B1A12": GND, "1": GND, "2": GND, "3": GND, "4": GND,
     "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN",
     "A8": "", "B8": ""}, "C165948", block=B, note="5 V sink only, no PD")
R("R1", "5.1k", "CC1", GND, B, note="UFP Rd")
R("R2", "5.1k", "CC2", GND, B, note="UFP Rd")
add("U1", f"{JLC}:USBLC6-2SC6", f"{JLC}:SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BL", "USBLC6-2SC6",
    {"1": "USB_DP", "6": "USB_DP", "3": "USB_DN", "4": "USB_DN", "2": GND, "5": "VBUS"}, "C7519", block=B)
C("C1", "10uF", "VBUS", GND, B)
add("U2", f"{JLC}:AMS1117-ADJ", f"{JLC}:SOT-223_L6.7-W3.5-P2.30-BR", "AMS1117-ADJ",
    {"3": "VBUS", "2": "+3V1", "4": "+3V1", "1": "VREG_ADJ"}, "C6188", block=B,
    note="Vout = 1.25*(1+R4/R3) + 55uA*R4 = 3.14 V (3.06-3.23 V worst case)")
R("R3", "220R", "+3V1", "VREG_ADJ", B)
R("R4", "330R", "VREG_ADJ", GND, B)
C("C2", "10uF", "+3V1", GND, B)
C("C3", "10uF", "+3V1", GND, B)
C("C4", "100nF", "+3V1", GND, B)
add("U3", f"{JLC}:ME6211C30M5G-N", f"{JLC}:SOT-23-5_L2.9-W1.6-P0.95-LS2.8-BL", "ME6211C30 (3.0 V)",
    {"1": "VBUS", "3": "NRF_PWR_EN", "2": GND, "4": "", "5": "+3V0_RF"}, "C403651", block=B,
    note="separate low-noise rail for the radio and RF switches; CE = ESP32 IO10 (nRF power/reset)")
C("C5", "1uF", "VBUS", GND, B)
C("C6", "4.7uF", "+3V0_RF", GND, B)

# --------------------------------------------------------------------------- ESP32-C3
B = "ESP32"
esp_pins = {str(n): GND for n in (1, 2, 11, 14) + tuple(range(36, 54))}
esp_pins.update({
    "3": "+3V1", "8": "ESP_EN",
    "5": "ESP_LED_N",            # IO2  strapping (must be high at boot): 10k pull-up, LED active low
    "6": "", "12": "", "13": "",  # IO3, IO0, IO1 spare
    # UART1 + nRF control, ordered to match the corridor lanes (any GPIO can carry UART on the C3)
    "16": "NRF_TXD",             # IO10 UART1 RX  <- nRF TX
    "18": "NRF_RXD",             # IO4  UART1 TX  -> nRF RX
    "19": "NRF_BOOT",            # IO5  -> nRF P0.01 (MCUboot serial recovery)
    "20": "NRF_CTS",             # IO6  UART1 RTS -> nRF CTS
    "21": "NRF_PWR_EN",          # IO7  RF LDO enable (nRF power / reset)
    "22": "ESP_IO8",             # IO8  strapping (high for download mode): 10k pull-up
    "23": "ESP_BOOT",            # IO9  BOOT button
    "26": "USB_DN", "27": "USB_DP",   # IO18/IO19 native USB-Serial/JTAG
    "30": "ESP_U0RXD", "31": "ESP_U0TXD",   # console UART0 (test points)
})
add("U4", f"{JLC}:ESP32-C3-MINI-1-N4", f"{JLC}:WIFIM-SMD_ESP32-C3-MINI-1", "ESP32-C3-MINI-1-N4",
    esp_pins, "C2838502", block=B, note="antenna end overhangs the board edge on the tab")
C("C7", "10uF", "+3V1", GND, B)
C("C8", "100nF", "+3V1", GND, B)
R("R5", "10k", "+3V1", "ESP_EN", B)
C("C9", "1uF", "ESP_EN", GND, B, note="EN RC delay")
R("R6", "10k", "+3V1", "ESP_LED_N", B)
R("R7", "10k", "+3V1", "ESP_IO8", B)
R("R8", "10k", "+3V1", "ESP_BOOT", B)
add("SW1", f"{JLC}:TS-1187A-B-A-B", f"{JLC}:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5", "BOOT",
    {"1": "ESP_BOOT", "2": "ESP_BOOT", "3": GND, "4": GND}, "C318884", block=B)
add("SW2", f"{JLC}:TS-1187A-B-A-B", f"{JLC}:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5", "RESET",
    {"1": "ESP_EN", "2": "ESP_EN", "3": GND, "4": GND}, "C318884", block=B)
R("R9", "1k", "+3V1", "LED_A", B)
add("D1", "Device:LED", FP_LED, "red", {"2": "LED_A", "1": "ESP_LED_N"}, "C2286", block=B,
    note="status LED, active low on IO2")
R("R12", "10k", "+3V1", "NRF_PWR_EN", B, note="RF LDO enabled unless the ESP32 pulls IO7 low")

# --------------------------------------------------------------------------- nRF52833
B = "nRF52833"
nrf = {
    "1": "NRF_DEC1",
    "2": "NRF_CTS", "3": "NRF_BOOT", "4": "NRF_RXD", "5": "NRF_TXD",   # UART1 + MCUboot recovery pin (top row)
    "6": "SW_LEAF_A", "7": "SW_LEAF_B",                                # leaf SPDTs (DFEGPIO)
    "8": "+3V0_RF", "9": "+3V0_RF", "10": GND, "11": "", "12": "", "13": "",
    "14": "SW_VC2", "15": "SW_VC1",                                    # root SP4T (DFEGPIO)
    "16": "NRF_RESET", "17": "",
    "18": "+3V0_RF", "19": "NRF_SWDIO", "20": "NRF_SWDCLK", "21": "NRF_DEC5",
    "22": "", "23": "", "24": "RF_ANT", "25": GND, "26": "NRF_DEC4_6", "27": "NRF_DEC3",
    "28": "NRF_XC1", "29": "NRF_XC2", "30": "+3V0_RF", "31": "", "32": "",
    "33": "", "34": "", "35": "", "36": "", "37": GND, "38": "NRF_DEC4_6", "39": "",
    "40": "+3V0_RF", "41": GND,
}
add("U5", "MCU_Nordic:nRF52833_QDxx", "Package_DFN_QFN:QFN-40-1EP_5x5mm_P0.4mm_EP3.6x3.6mm",
    "nRF52833-QDAA", nrf, "C3007767", block=B,
    note="Nordic reference circuit configuration 6 (PS v1.3 fig. 208): ext. VDD, no DC/DC, no USB, no NFC")
# reference designators in the notes refer to Nordic's figure 208
C("C10", "100nF", "NRF_DEC1", GND, B, note="ref C5")
C("C11", "4.7uF", "+3V0_RF", GND, B, note="ref C6, VDD pin 8")
C("C12", "100nF", "+3V0_RF", GND, B, note="ref C7, VDD pin 18")
C("C13", "820pF", "NRF_DEC5", GND, B, note="ref C8")
C("C14", "100pF", "NRF_DEC3", GND, B, note="ref C10")
C("C15", "100nF", "+3V0_RF", GND, B, note="ref C11, VDD pin 30")
C("C16", "1uF", "+3V0_RF", GND, B, note="ref C12, VDD pin 40")
C("C17", "1uF", "NRF_DEC4_6", GND, B, note="ref C13")
add("Y1", f"{JLC}:X201632MKB4SI", f"{JLC}:CRYSTAL-SMD_4P-L2.0-W1.6-BL", "32MHz CL8pF",
    {"1": "NRF_XC1", "3": "NRF_XC2", "2": GND, "4": GND}, "C718072", block=B,
    note="2016, CL 8 pF, +-10 ppm, ESR 80 ohm max (nRF limit 100 ohm for C0 <= 3 pF)")
C("C18", "12pF", "NRF_XC1", GND, B, note="ref C1")
C("C19", "12pF", "NRF_XC2", GND, B, note="ref C2")
# RF matching network (ref C3, L1, C4, L2)
C("C20", "1.0pF", "RF_ANT", GND, B, note="ref C3, ground to VSS_PA (pin 25)")
L("L1", "4.7nH", "RF_ANT", "RF_M1", B, note="ref L1")
C("C21", "1.2pF", "RF_M1", GND, B, note="ref C4")
L("L2", "2.2nH", "RF_M1", "RF_50", B, note="ref L2")

# --------------------------------------------------------------------------- RF switch tree
B = "RF switch"
R("R16", "0R", "RF_50", "RF_SW", B, note="RF select: fitted = radio to switch tree")
R("R17", "0R", "RF_50", "RF_UFL", B, dnp=True, note="RF select: fit (and remove R16) for conducted tests")
add("J2", "Connector:Conn_Coaxial", "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical", "U.FL",
    {"1": "RF_UFL", "2": GND}, "C5299419", block=B, note="GT-RF1125A-01G (U.FL compatible)")
C("C22", "10pF", "RF_SW", "ROOT_RFC", B, note="DC block (10 pF: series resonance near 2.4 GHz)")
# root SP4T: leaf order is fixed by the layout (gen_pcb.py checks it)
ROOT_TO_LEAF = {"5": "UR", "7": "UL", "12": "LL", "14": "LR"}       # RF4, RF3, RF2, RF1 (root rotated 90 deg)
ROOT_STATE = {"14": (0, 0), "12": (0, 1), "7": (1, 0), "5": (1, 1)}  # (VC1, VC2), datasheet table 4
root = {str(n): GND for n in (1, 3, 4, 6, 11, 13, 15)}
root.update({"2": "ROOT_RFC", "8": "SW_VC1", "9": "SW_VC2", "10": "+3V0_RF"})
for pin, leaf in ROOT_TO_LEAF.items():
    root[pin] = f"ROOT_{leaf}"
add("U6", f"{JLC}:SKY13575-639LF", f"{JLC}:QFN-14_L1.6-W1.6-P0.40-BL-EP0.7", "SKY13575-639LF", root,
    "C2654730", block=B, note="SP4T, absorptive, 0.4/0.5 us typ/max")
C("C23", "100nF", "+3V0_RF", GND, B)
C("C24", "100pF", "+3V0_RF", GND, B)
# leaves: (ref, leaf, OUTPUT1 element, OUTPUT2 element)
LEAVES = [("U7", "UR", "NE", "N"), ("U8", "UL", "NW", "W"), ("U9", "LL", "SW", "S"), ("U10", "LR", "SE", "E")]
LEAF_STATE = {"1": (0, 1), "3": (1, 0)}   # OUTPUT -> (VCTL1, VCTL2) = (SW_LEAF_A, SW_LEAF_B)
cref = 25
for ref, leaf, e1, e2 in LEAVES:
    C(f"C{cref}", "10pF", f"ROOT_{leaf}", f"LEAFIN_{leaf}", B, note="DC block"); cref += 1
    add(ref, f"{JLC}:SKY13351-378LF", f"{JLC}:DFN-6_L1.0-W1.0-P0.35-BL-EP0.15", "SKY13351-378LF",
        {"5": f"LEAFIN_{leaf}", "1": f"LEAFOUT_{e1}", "3": f"LEAFOUT_{e2}", "2": GND,
         "6": "SW_LEAF_A", "4": "SW_LEAF_B"}, "C129189", block=B, note=f"leaf {leaf}")
    for e in (e1, e2):
        C(f"C{cref}", "10pF", f"LEAFOUT_{e}", f"ANT_{e}", B, note=f"DC block, feed {e}"); cref += 1

# --------------------------------------------------------------------------- antennas
B = "Antennas"
ELEMENTS = ["NW", "N", "NE", "E", "SE", "S", "SW", "W"]
for i, e in enumerate(ELEMENTS, 1):
    add(f"AE{i}", "Device:Antenna", "aoa:Patch_2441_1p6", f"patch {e}", {"1": f"ANT_{e}"}, in_bom=False,
        block=B, note="PCB copper, geometry from sim/geom.py")
    add(f"NT{i}", "Device:NetTie_2", "aoa:NetTie_Stub", f"stub short {e}", {"1": f"ANT_{e}", "2": GND},
        in_bom=False, block=B, note="shorted end of the matching stub (DC path to GND)")

# --------------------------------------------------------------------------- test points / mechanical
B = "Test"
tps = ["VBUS", "+3V1", "+3V0_RF", GND, GND, "NRF_TXD", "NRF_RXD", "ESP_U0TXD", "ESP_U0RXD",
       "SW_VC1", "SW_VC2", "SW_LEAF_A", "SW_LEAF_B", "NRF_SWDIO", "NRF_SWDCLK", "NRF_RESET",
       "NRF_BOOT", "ESP_EN", "ESP_BOOT", "NRF_PWR_EN"]
for i, n in enumerate(tps, 1):
    TP(f"TP{i}", n, B)
for i in range(1, 5):
    add(f"H{i}", "Mechanical:MountingHole", "MountingHole:MountingHole_3.2mm_M3", "M3", {}, in_bom=False, block=B)
for i in range(1, 4):
    add(f"FID{i}", "Mechanical:Fiducial", "Fiducial:Fiducial_1mm_Mask2mm", "fiducial", {}, in_bom=False, block=B)


# --------------------------------------------------------------------------- helpers
def nets():
    out = {}
    for p in PARTS:
        for pin, n in p.pins.items():
            if n:
                out.setdefault(n, []).append((p.ref, pin))
    return out


def part(ref):
    return next(p for p in PARTS if p.ref == ref)


def switch_truth_table():
    """element -> (SW_VC1 = P0.17, SW_VC2 = P0.15, SW_LEAF_A = P1.09, SW_LEAF_B = P0.11)."""
    leaf_pin = {v: k for k, v in ROOT_TO_LEAF.items()}
    tt = {}
    for ref, leaf, e1, e2 in LEAVES:
        vc = ROOT_STATE[leaf_pin[leaf]]
        tt[e1] = vc + LEAF_STATE["1"]
        tt[e2] = vc + LEAF_STATE["3"]
    return {e: tt[e] for e in ELEMENTS}


if __name__ == "__main__":
    n = nets()
    single = [k for k, v in n.items() if len(v) < 2 and not k.startswith("ESP_U0")]
    print(len(PARTS), "parts,", len(n), "nets; single-pin nets:", single)
    for e, s in switch_truth_table().items():
        print(e, s)
