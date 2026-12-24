import h5py, numpy as np
from scipy.signal import hilbert
from PIL import Image

f = h5py.File("work/ucsd/ut.mat", "r")
A = f["AScan"]
print("chunks", A.chunks)
a = A[()].T.astype("f4")
a -= np.median(a[:, -200:], 1, keepdims=True)
E = np.empty_like(a)
for i in range(0, len(a), 4096):
    E[i : i + 4096] = np.abs(hilbert(a[i : i + 4096], axis=1))
np.save("work/ucsd/env.npy", E.astype("f4"))
m = E.max(1)
for s in ((211, 311), (311, 211)):
    q = m.reshape(s)
    print(
        s,
        "roughness along",
        np.abs(np.diff(q, axis=0)).mean().round(1),
        np.abs(np.diff(q, axis=1)).mean().round(1),
    )
med = np.median(E, 0)
pk = [i for i in range(3, 2045) if med[i] == med[i - 3 : i + 4].max() and med[i] > 0.03 * med.max()]
print(
    "median peaks",
    [(i, int(med[i])) for i in pk][:30],
    "max",
    med.max(),
    "clip share",
    (np.abs(a).max(1) >= 2040).mean(),
)
