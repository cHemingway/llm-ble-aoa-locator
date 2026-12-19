"""Preview render of the case (exploded: shell, board outline, lid) -> case/out/case.png."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


HERE = os.path.dirname(os.path.abspath(__file__))


def read_stl(path):
    import struct
    data = open(path, "rb").read()
    if data[:5] == b"solid" and b"facet" in data[:300]:
        v = [list(map(float, l.split()[1:])) for l in data.decode().splitlines() if l.strip().startswith("vertex")]
        return np.array(v).reshape(-1, 3, 3)
    n = struct.unpack("<I", data[80:84])[0]
    a = np.frombuffer(data[84:84 + n * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    return a["v"].reshape(-1, 3, 3)


fig = plt.figure(figsize=(12, 8), dpi=110)
ax = fig.add_subplot(projection="3d")
for name, dz, col in (("shell", 0, (0.55, 0.6, 0.7)), ("lid", 25, (0.85, 0.85, 0.75))):
    t = read_stl(os.path.join(HERE, "out", f"{name}.stl")) + np.array([0, 0, dz])
    ax.add_collection3d(Poly3DCollection(t, facecolor=col, edgecolor="none", alpha=0.9 if name == "shell" else 0.55))
ax.set_xlim(-110, 135); ax.set_ylim(-100, 100); ax.set_zlim(-60, 60)
ax.set_box_aspect((245, 200, 120)); ax.view_init(28, -60); ax.set_axis_off()
ax.set_title("AoA locator case, exploded (lid lifted 25 mm); ceiling side down in this view")
plt.savefig(os.path.join(HERE, "out", "case.png"), bbox_inches="tight")
