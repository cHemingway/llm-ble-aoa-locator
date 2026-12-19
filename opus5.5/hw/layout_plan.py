"""Board-level geometry shared by gen_pcb.py and route.py (geom coordinates:
mm, origin = array centre, +y towards the N patch row).

The antenna copper (patches, feeds, stubs, via fences) comes unchanged from
sim/geom.py. This file adds what the simulation did not contain: the switch
tree arms from the root SP4T to the four leaf SPDTs, the placement of every
other part, the board outline and the electronics tab.
"""
import os
import sys

import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sim"))
import geom  # noqa: E402

P = geom.Params()
LAY = geom.array_layout(P)
X0, Y0, X1, Y1 = LAY.board                       # main board (array) outline
TAB = (X1, 10.0, X1 + 32.0, 56.0)                # electronics tab on the +x edge
BOARD = unary_union([box(X0, Y0, X1, Y1), box(*TAB)])

# --------------------------------------------------------------------------- switch tree
LEAF = {k: np.array(v) for k, v in LAY.leaves.items()}       # leaf SPDT centres
LEAF_ROT = {"UR": 180, "UL": 270, "LL": 0, "LR": 90}           # outputs: up, left, down, right
ROOT = np.array([0.0, 0.0])
ROOT_ROT = 90                                                  # RFC faces +x, controls face -x
W_RF = P.w                                                     # 50 ohm GCPW
ARM_X = 5.0                                                    # UL/LL arm verticals at x = -ARM_X


def leaf_input(name):
    """Point where the arm reaches the leaf INPUT pad (pin 5)."""
    c = LEAF[name]
    d = {"UR": (0, -1), "UL": (1, 0), "LL": (0, 1), "LR": (-1, 0)}[name]
    return c + LEAF_CAP_OUT * np.array(d)


LEAF_IN_PAD = 0.49      # leaf INPUT pad centre from the leaf centre
LEAF_CAP_C = 1.80       # arm DC-block cap centre from the leaf centre (clears the control escapes)
LEAF_CAP_OUT = LEAF_CAP_C + 0.48   # outer cap pad (arm end)


def leaf_dir(name):
    return np.array({"UR": (0, -1), "UL": (1, 0), "LL": (0, 1), "LR": (-1, 0)}[name], float)


ROOT_PIN = {"UR": (0.40, 0.79), "UL": (-0.40, 0.78), "LL": (-0.40, -0.79), "LR": (0.41, -0.79)}
START = 2.6   # straight exit from the root pad before the first bend (leaves room for the control pins)
EXIT_Y = 2.3  # the 0.8 mm-pitch root RF pins exit narrow (0.2 mm) to |y| = EXIT_Y, then jog to x = +-JOG_X
JOG_X = 1.1   # where the 50 ohm width starts, so neighbouring arms clear each other
N_NARROW = 3  # number of leading arm points joined by the narrow exit track
ARM_Y = 27.0  # height of the UR (and -height of the LL) horizontal run


def arms():
    """Monotone Manhattan arms, so every arm length = |dx| + |dy| from the root pad
    to its leaf input; the leaves sit at (+-P/2, +-P/2), so all four are equal.
    All four leave the root narrow and jog to x = +-JOG_X (the RF pins are 0.8 mm apart);
    UR/LR then run straight up/down (keeps the radio side, +x, open), UL/LL jog out to x = -ARM_X."""
    ur_in, ul_in, ll_in, lr_in = (leaf_input(k) for k in ("UR", "UL", "LL", "LR"))
    p = ROOT_PIN
    ur = [p["UR"], (p["UR"][0], EXIT_Y), (JOG_X, EXIT_Y), (JOG_X, ARM_Y), (ur_in[0], ARM_Y), tuple(ur_in)]
    lr = [p["LR"], (p["LR"][0], -EXIT_Y), (JOG_X, -EXIT_Y), (JOG_X, lr_in[1]), tuple(lr_in)]
    ul = [p["UL"], (p["UL"][0], EXIT_Y), (-JOG_X, EXIT_Y), (-JOG_X, p["UL"][1] + START), (-ARM_X, p["UL"][1] + START),
          (-ARM_X, ul_in[1]), tuple(ul_in)]
    ll = [p["LL"], (p["LL"][0], -EXIT_Y), (-JOG_X, -EXIT_Y), (-JOG_X, p["LL"][1] - START),
          (-ARM_X, p["LL"][1] - START), (-ARM_X, -ARM_Y), (ll_in[0], -ARM_Y), tuple(ll_in)]
    return {"UR": ur, "UL": ul, "LL": ll, "LR": lr}


ARMS = arms()
ARM_LEN = {k: LineString(v).length for k, v in ARMS.items()}

# ring that carries the switch control nets around the root (top layer between the
# arms, a short bottom-layer hop under each arm at the same distance from the root)
RING_NETS = ["SW_VC1", "SW_VC2", "SW_LEAF_A", "SW_LEAF_B", "+3V0_RF"]
# bottom-layer hop windows (x0, y0, x1, y1): one under each arm pair, identical for all four arms
CROSSINGS = [(-14.5, 9.0, 7.5, 12.4), (-14.5, -12.4, 7.5, -9.0)]

