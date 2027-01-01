"""Which rasteriser produced the shared 450 px mask? Box coverage vs analytic AA."""

import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"
S = 450


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def alpha_of(p):
    im = Image.open(io.BytesIO(payload(open(p, "rb").read())))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)


obs = alpha_of("icon-check/image-2")
xs = np.arange(S) + 0.5
D = np.abs(xs - S / 2.0)


def half_width(n, A, ssy):
    """half-width of the superellipse for each sub-row; returns (ssy*S, ) array"""
    sub = (np.arange(S * ssy) + 0.5) / ssy
    dy = np.abs(sub - S / 2.0) / A
    t = np.clip(1.0 - dy ** n, 0.0, None)
    return (A * t ** (1.0 / n)).reshape(S, ssy)


def model(n, A, kind="box", ssy=16):
    hw = half_width(n, A, ssy)
    if kind == "box":
        cov = np.clip(hw[:, :, None] + 0.5 - D[None, None, :], 0.0, 1.0)
    elif kind == "half":            # pixel-centre rule shifted by 0.5 (some rasterisers)
        cov = np.clip(hw[:, :, None] + 0.0 - D[None, None, :] + 0.5, 0.0, 1.0)
    return cov.mean(axis=1) * 255.0


def rms_of(m):
    return float(np.sqrt(((m - obs) ** 2).mean()))


print("=== box coverage, 16 sub-rows per row, exact horizontal area ===")
best = None
for n in np.arange(3.8, 4.61, 0.02):
    for A in np.arange(224.0, 229.51, 0.1):
        s = rms_of(model(n, A))
        if best is None or s < best[0]:
            best = (s, A, n)
print("  best: n = %.2f, A = %.2f, RMS %.3f/255" % (best[2], best[1], best[0]))
m = model(best[2], best[1])
d = np.abs(m - obs)
vals_o, cnt_o = np.unique(obs, return_counts=True)
print("  model levels %d (observed %d) | mean|da| %.3f | px>16 %d | px>64 %d | max %.0f"
      % (len(np.unique(np.round(m))), len(vals_o), d.mean(),
         int((d > 16).sum()), int((d > 64).sum()), d.max()))

print("\n  sub-row convergence for that shape:")
for ssy in (1, 2, 4, 8, 16, 32, 64):
    print("    %2d sub-rows: RMS %.3f" % (ssy, rms_of(model(best[2], best[1], ssy=ssy))))

print("\n=== where the residual sits ===")
ys, xsx = np.nonzero(d > 8)
print("  %d px differ by more than 8/255; row range %d..%d, col range %d..%d"
      % (len(ys), ys.min(), ys.max(), xsx.min(), xsx.max()))
print("  mean |da| on partial px: %.1f ; on fully opaque/transparent px: %.3f"
      % (d[(obs > 0) & (obs < 255)].mean(), d[(obs == 0) | (obs == 255)].mean()))

print("\n=== signed residual by column bucket along the top edge (row 0..120) ===")
sub = (m - obs)[:120, :]
for x0 in range(0, 200, 25):
    print("  x %3d-%3d : mean %+6.2f  max|%5.1f|" % (x0, x0 + 24, sub[:, x0 : x0 + 25].mean(),
                                                      np.abs(sub[:, x0 : x0 + 25]).max()))
