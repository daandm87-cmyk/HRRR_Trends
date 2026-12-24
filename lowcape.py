"""Low-CAPE tornado setup, run by run: does each HRRR run put a storm in air that can
make a winter tornado, and do the runs agree or back off?

For high-shear, low-CAPE days (mostly the cool season), when HRRR's 2-5 km rotation
tracks and the usual STP cut-offs stay quiet. Same levels as MesoXV's low-CAPE map, but
from each run's own forecast:
  1 low     STP LC_STP[0]+ nearby
  2 medium  STP LC_STP[1]+ and a storm (REFC 40+ dBZ) nearby
  3 high    STP LC_STP[2]+ and a storm nearby
"Nearby" = 40 km. Needs some CAPE and 35+ kt of 0-6 km shear. An index, not a probability.
Tested on the 12Z runs of 99 winter days (see CLAUDE.md): 6-15 h ahead, high had 23x the
average tornado rate and medium 9x, but STP 0.2-0.5 with a storm only 3x, hence low.
"""
from __future__ import annotations

import concurrent.futures as cf
import os

import numpy as np
from scipy.ndimage import maximum_filter

import data
import grids

AGL = " m above ground"
FIELDS = {"cape": ("CAPE", "surface"), "srh": ("HLCY", "1000-0" + AGL), "u6": ("VUCSH", "0-6000" + AGL),
          "v6": ("VVCSH", "0-6000" + AGL), "t": ("TMP", "2" + AGL), "td": ("DPT", "2" + AGL),
          "refc": ("REFC", "entire atmosphere")}
STEP = 2                    # every 2nd HRRR point: 6 km, as tested
LC_STP = (0.2, 0.5, 1.0)     # low, medium, high
LC_CAPE_MIN = 25.0          # J/kg within 40 km: some at all
LC_CAPE_LOW = 1000.0        # J/kg: above this it isn't a low-CAPE setup
LC_SHEAR_MS = 18.0          # 35 kt
LC_STORM_DBZ = 40.0
LC_NEAR_KM = 40.0
SHOW_SHARE = 0.005          # a level counts for a region when it covers this share of it


def stp(cape, srh1, shear6, lcl_m):
    """Fixed-layer STP from HRRR's own fields (shear in m/s, LCL from the 2 m spread)."""
    shr = np.where(shear6 < 12.5, 0.0, np.minimum(shear6, 30.0) / 20.0)
    return cape / 1500.0 * np.clip(srh1, 0, None) / 150.0 * np.clip((2000.0 - lcl_m) / 1000.0, 0, 1) * shr


def levels(a, dx_m):
    """{field: 2-D} -> (level 0-3, STP where the setup exists, highest CAPE within 40 km)"""
    r = int(round(LC_NEAR_KM * 1000.0 / dx_m))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    circle = yy ** 2 + xx ** 2 <= (r + 0.3) ** 2
    near = lambda f: maximum_filter(f, footprint=circle)
    s6 = np.hypot(a["u6"], a["v6"])
    s = stp(a["cape"], a["srh"], s6, 125.0 * np.clip(a["t"] - a["td"], 0, None))
    cape = near(a["cape"])
    ok = (s6 >= LC_SHEAR_MS) & (cape >= LC_CAPE_MIN)
    sn = np.where(ok, near(s), 0.0)
    storm = near(a["refc"]) >= LC_STORM_DBZ
    lv = (sn >= LC_STP[0]).astype(np.uint8)
    lv[storm & (sn >= LC_STP[1])] = 2
    lv[storm & (sn >= LC_STP[2])] = 3
    return lv, np.where(s6 >= LC_SHEAR_MS, s, 0.0).astype(np.float16), cape.astype(np.float32)


_GRID = {}


def _load(job):
    """Worker process: one run and forecast hour. None if HRRR's file isn't there."""
    run, f, extent = job
    try:
        paths = data.fetch(data.hrrr_url(run, f, "sfc"), list(FIELDS.values()))
    except data.Missing:
        return None
    a = {}
    for k, w in FIELDS.items():
        v, g = data.decode(paths[w])
        if extent not in _GRID:
            _GRID[extent] = grids.AnalysisGrid(g, extent, step=STEP)
        a[k] = np.nan_to_num(_GRID[extent].take(v)).astype(np.float32)
    for w in FIELDS.values():               # about 9 MB an hour, 1 GB a build: don't keep it
        try:
            os.remove(paths[w])
        except OSError:
            pass
    lv, s, cape = levels(a, _GRID[extent].dx)
    return lv, s, cape > LC_CAPE_LOW


class Store:
    """Level maps per (run, forecast hour), kept between live builds."""

    def __init__(self, extent):
        self.extent = tuple(extent)
        self.got = {}

    def grid(self, hrrr_grid):
        return grids.AnalysisGrid(hrrr_grid, self.extent, step=STEP)

    def fill(self, pairs, workers):
        todo = [p for p in dict.fromkeys(pairs) if p not in self.got]
        jobs = [(r, f, self.extent) for r, f in todo]
        if workers > 1 and len(jobs) > 1:
            with cf.ProcessPoolExecutor(workers) as ex:       # processes: eccodes isn't thread-safe
                res = list(ex.map(_load, jobs))
        else:
            res = [_load(j) for j in jobs]
        self.got.update(zip(todo, res))
        return sum(1 for x in res if x is None)

    def forget(self, keep_runs):
        keep = set(keep_runs)
        for p in [p for p in self.got if p[0] not in keep]:
            self.got.pop(p)


def window_levels(store, runs, hrs, fhour, covers):
    """{run: highest level over the window's hours, or None if the run doesn't reach them}"""
    out = {}
    for r in runs:
        have = [store.got.get((r, fhour(r, v))) for v in hrs if covers(r, v)]
        have = [h[0] for h in have if h is not None]
        out[r] = np.max(np.stack(have), axis=0) if have else None
    return out


def agreement(lv):
    """(count of runs at medium or high, runs that reach the window)"""
    have = [a for a in lv.values() if a is not None]
    return (np.sum([a >= 2 for a in have], axis=0).astype(np.int8), len(have)) if have else (None, 0)


def summary(lv, mask):
    """A region's cell in the table: [level shown, % of the region at medium or high]"""
    v = lv[mask]
    top = next((k for k in (3, 2, 1) if (v >= k).mean() >= SHOW_SHARE), 0)
    return [top, round(100.0 * float((v >= 2).mean()), 1)]


def trend(store, runs, hrs, mask, fhour, covers):
    """How a region changes from run to run, over the hours every run reaches so they
    compare fairly. {run: {"area": mean % at medium or high, "peak": highest STP}}, those
    hours, and whether the setup is mostly above the low-CAPE limit. Area is the one to
    read: the highest STP is a single grid point and jumps around."""
    both = [v for v in hrs if all(covers(r, v) and store.got.get((r, fhour(r, v))) is not None for r in runs)]
    out, setup, more = {}, 0, 0
    for r in runs:
        got = [store.got[(r, fhour(r, v))] for v in both]
        out[r] = {"area": round(100.0 * float(np.mean([(lv[mask] >= 2).mean() for lv, _, _ in got])), 1) if got else 0.0,
                  "peak": round(max((float(s[mask].max()) for _, s, _ in got), default=0.0), 1)}
        setup += sum(int((lv[mask] >= 1).sum()) for lv, _, _ in got)
        more += sum(int(((lv[mask] >= 1) & m[mask]).sum()) for lv, _, m in got)
    return out, both, bool(setup and more > 0.5 * setup)


def verdict(area):
    """Plain words for the areas, newest run first: the newest two runs against the oldest two."""
    if len(area) < 4:
        return "", ""
    new, old = (area[0] + area[1]) / 2, (area[-1] + area[-2]) / 2
    if max(new, old) < 0.5:
        return "quiet", "Little or nothing in any run"
    word = "building" if new > 1.4 * old else "backing off" if new < old / 1.4 else "steady"
    return word, "%.1f%% of the area in the oldest two runs, %.1f%% in the newest two" % (old, new)
