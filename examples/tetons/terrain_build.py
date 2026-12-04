"""terrain_build.py -- cut the scene's terrain out of the U.S. Geological Survey's elevation tiles.

    python terrain_build.py USGS_1_n44w111.tif USGS_13_n44w111.tif [--check LAT LON]

Writes terrain.bin and terrain.json beside this file. The tiles are public domain, large (51
and 415 MB) and not kept here: reference/README.md has their addresses and checksums, and this
script refuses a file whose checksum is not the one recorded. Three grids are cut, finest first:

  near     the 1/3 arc-second tile as it is, about the river bend
  crest    the 1/3 arc-second tile over the range, each 2 x 2 block's HIGHEST cell. A skyline is
           an upper edge, and the highest cell keeps a summit that a mean would lower.
  valley   the 1 arc-second tile as it is, from the range's foot across the valley

Heights are whole metres. --check prints what the reduction costs: the skyline seen from a
point, from the grids written against the full 1/3 arc-second tile.

Needs numpy and rasterio (pixi exec --spec rasterio --spec numpy -- python terrain_build.py ...).
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent

SOURCES = {
    "1": dict(title="USGS 1 Arc Second n44w111 20250122",
              url="https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/current/n44w111/USGS_1_n44w111.tif",
              sha256="ec3e6b490cdd5035af94952a0d6b4415c42b15da6a85ebeae75edaeb51c9afe5"),
    "13": dict(title="USGS 1/3 Arc Second n44w111 20250122",
               url="https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n44w111/USGS_13_n44w111.tif",
               sha256="4b2b5a46a724e8b0f1324d0b74089be62ec09e4e0791ff0f52cd43829579b12f"),
}
# name, tile, (west, south, east, north), cells to a block, how a block is reduced
GRIDS = (
    ("near", "13", (-110.652, 43.738, -110.606, 43.772), 1, "as it is"),
    ("crest", "13", (-110.890, 43.620, -110.750, 43.810), 2, "highest"),
    ("valley", "1", (-110.760, 43.690, -110.560, 43.820), 1, "as it is"),
)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def window(path, box):
    """-> (heights, rows x columns, north row first; west edge, cell width, north edge, cell
    height (negative)), all in degrees."""
    import rasterio
    from rasterio.windows import from_bounds
    with rasterio.open(path) as src:
        win = from_bounds(*box, src.transform).round_offsets().round_lengths()
        z = src.read(1, window=win)
        tr = src.window_transform(win)
    if (z < -1000).any():
        raise SystemExit(f"{path}: the window {box} has cells with no data")
    return z.astype("float64"), (tr.c, tr.a, tr.f, tr.e)


def reduce(z, g, k, how):
    if k == 1:
        return z, g
    rows, cols = (z.shape[0] // k) * k, (z.shape[1] // k) * k
    blocks = z[:rows, :cols].reshape(rows // k, k, cols // k, k)
    out = blocks.max(axis=(1, 3)) if how == "highest" else blocks.mean(axis=(1, 3))
    return out, (g[0], g[1] * k, g[2], g[3] * k)


def pack(z):
    """Whole metres, each row as differences from the cell to its west, the bytes of the low
    halves then the high halves, deflated. ground.py undoes it with the standard library."""
    import numpy as np
    m = np.rint(z).astype("int64")
    if m.min() < 0 or m.max() > 32000:
        raise SystemExit("a height outside 0..32000 m")
    d = m.copy()
    d[:, 1:] = m[:, 1:] - m[:, :-1]
    zig = np.where(d >= 0, 2 * d, -2 * d - 1).astype("<u2").ravel()
    raw = zig.astype("<u2").tobytes()
    return zlib.compress(raw[0::2] + raw[1::2], 9)


def sample(z, g, lat, lon):
    import numpy as np
    fj, fi = (lon - g[0]) / g[1] - 0.5, (lat - g[2]) / g[3] - 0.5
    j = np.clip(np.floor(fj).astype(int), 0, z.shape[1] - 2)
    i = np.clip(np.floor(fi).astype(int), 0, z.shape[0] - 2)
    u, v = np.clip(fj - j, 0, 1), np.clip(fi - i, 0, 1)
    return (z[i, j] * (1 - u) + z[i, j + 1] * u) * (1 - v) + (z[i + 1, j] * (1 - u) + z[i + 1, j + 1] * u) * v


def skyline(z, g, lat0, lon0, h0, az):
    """The highest angle of the ground along each bearing, 5 to 30 km out, on a round Earth
    with the usual bending of light (as ground.py has it)."""
    import numpy as np
    d = np.arange(5000.0, 30000.0, 8.0)
    a, dd = np.meshgrid(np.radians(az), d, indexing="ij")
    lat = lat0 + np.degrees(dd * np.cos(a) / 6367000.0)
    lon = lon0 + np.degrees(dd * np.sin(a) / (6378137.0 * math.cos(math.radians(lat0))))
    drop = (1 - 0.13) * dd ** 2 / (2 * 6371000.0)
    return np.degrees(np.arctan2(sample(z, g, lat, lon) - h0 - drop, dd)).max(axis=1)


def main(argv):
    import numpy as np
    tiles = {"1": argv[0], "13": argv[1]}
    for key, path in tiles.items():
        got = sha256(path)
        if got != SOURCES[key]["sha256"]:
            raise SystemExit(f"{path}: sha256 {got} is not the file this scene was cut from")
    blob, grids, kept = b"", [], {}
    for name, tile, box, k, how in GRIDS:
        full, g0 = window(tiles[tile], box)
        z, g = reduce(full, g0, k, how)
        z = np.rint(z)
        data = pack(z)
        grids.append(dict(name=name, tile=SOURCES[tile]["title"], box=list(box), block=k, reduced=how,
                          west=g[0], north=g[2], dlon=g[1], dlat=g[3], cols=int(z.shape[1]),
                          rows=int(z.shape[0]), offset=len(blob), length=len(data),
                          lowest=int(z.min()), highest=int(z.max())))
        blob += data
        kept[name] = (z, g, full, g0)
        print(f"{name:7s} {z.shape[1]} x {z.shape[0]} cells, {len(data):,} bytes, {int(z.min())} to {int(z.max())} m")
    head = dict(units="metres above the North American Vertical Datum of 1988; degrees, NAD 83",
                packing="see terrain_build.pack", sources=SOURCES, grids=grids)
    if "--check" in argv:
        lat0, lon0 = (float(v) for v in argv[argv.index("--check") + 1:][:2])
        z, g, full, g0 = kept["crest"]
        near = kept["near"]
        h0 = float(sample(near[0], near[1], np.array([lat0]), np.array([lon0]))[0]) + 2.0
        az = np.arange(238.0, 284.0, 0.02)
        diff = skyline(z, g, lat0, lon0, h0, az) - skyline(full, g0, lat0, lon0, h0, az)
        one = skyline(*window(tiles["1"], GRIDS[1][2]), lat0, lon0, h0, az) - skyline(full, g0, lat0, lon0, h0, az)
        head["reduction"] = dict(
            seen_from=[lat0, lon0], bearings=[238.0, 284.0],
            crest_grid_against_the_full_tile_deg=dict(mean=float(diff.mean()), rms=float(np.sqrt((diff ** 2).mean())),
                                                      worst=float(np.abs(diff).max())),
            one_arc_second_tile_against_the_full_tile_deg=dict(mean=float(one.mean()), rms=float(np.sqrt((one ** 2).mean())),
                                                               worst=float(np.abs(one).max())))
        print(json.dumps(head["reduction"], indent=1))
    (HERE / "terrain.bin").write_bytes(blob)
    head["sha256"] = hashlib.sha256(blob).hexdigest()
    (HERE / "terrain.json").write_text(json.dumps(head, indent=1) + "\n")
    print(f"terrain.bin {len(blob):,} bytes")


if __name__ == "__main__":
    main(sys.argv[1:])
