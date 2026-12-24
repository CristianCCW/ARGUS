# 375 uncompressed 8-bit TIFF slices -> work/ucsd/ct.npy (slice, y, x), in-plane mean of 2x2
import tarfile, sys, re, struct, numpy as np

t = tarfile.open(sys.argv[1])
m = {
    int(re.search(r"TC-24-31-1(\d+)\.tif", x.name)[1]): x
    for x in t.getmembers()
    if re.search(r"TC-24-31-1\d+\.tif$", x.name)
}
k = sorted(m)
print("slices", k[0], k[-1], len(k), "gaps", set(range(k[0], k[-1] + 1)) - set(k))
first = t.extractfile(m[k[0]]).read(400)
print(first[170:194])
print("res", [struct.unpack(">II", first[a : a + 8]) for a in (194, 202)])
V = np.lib.format.open_memmap(sys.argv[2], "w+", "u1", (len(k), 958, 1167))
for x in sorted(m.items(), key=lambda q: q[1].offset_data):
    b = (
        np.frombuffer(t.extractfile(x[1]).read(), "u1")[210 : 210 + 2334 * 1917]
        .reshape(1917, 2334)[:1916]
        .astype("u2")
    )
    V[x[0] - k[0]] = (b[::2, ::2] + b[1::2, ::2] + b[::2, 1::2] + b[1::2, 1::2]) // 4
V.flush()
print("mean by slice", V[::12].mean((1, 2)).round(1))
