"""Plot a Layout (top copper) to PNG for review."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from shapely.ops import unary_union
import geom


def draw(lay, fn, title=""):
    fig, ax = plt.subplots(figsize=(9, 9))
    def fill(g, **kw):
        for pg in getattr(g, "geoms", [g]):
            if pg.is_empty:
                continue
            x, y = pg.exterior.xy
            ax.fill(x, y, **kw)
            for hole in pg.interiors:
                hx, hy = hole.xy
                ax.fill(hx, hy, color="white")
    x0, y0, x1, y1 = lay.board
    ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], "k-", lw=1)
    fill(unary_union(lay.patch_polys()), color="#d4a017")
    fill(unary_union(lay.ground_polys()), color="#888888", alpha=0.6)
    fill(unary_union(lay.strip_polys()), color="#b5651d")
    for (a, b) in lay.via_walls():
        ax.plot([a[0], b[0]], [a[1], b[1]], "g-", lw=0.6)
    for f in lay.feeds:
        ax.plot(*f.path[0], "rx")
        ax.annotate(f.name, f.path[0], fontsize=7, color="r")
    for n, cx, cy, r in lay.patches:
        ax.text(cx, cy, f"{n}\nrot{r}", ha="center", va="center", fontsize=8)
    ax.set_aspect("equal"); ax.grid(alpha=0.3); ax.set_title(title)
    fig.savefig(fn, dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    p = geom.Params()
    draw(geom.array_layout(p), sys.argv[1] if len(sys.argv) > 1 else "array_layout.png", "array top copper")
