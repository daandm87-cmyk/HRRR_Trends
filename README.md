# HRRR Trends

**Run-to-run consistency of HRRR storm tracks, for storm chasing.** Every hour a new
HRRR run comes out, and the storms it forecasts shift, appear and disappear from run to
run. This page lays the newest run and the five before it on top of each other, hour
by hour, so you can see at a glance whether the model keeps putting rotating storms in
the same place (a forecast you can lean on) or keeps changing its mind.

Live page (when running): https://daandm87-cmyk.github.io/HRRR_Trends/

## What's on the page

- **All runs on top of each other:** each run's rotating storms (2-5 km updraft
  helicity of 75 m2/s2 or more during the hour) in its own colour, newest in black.
  Click a run to switch it off.
- **Flip through the runs:** oldest to newest, one at a time, so a shift north or a
  slowdown shows up as movement.
- **Agreement between runs:** how many of the six runs have a rotating storm within
  25 miles of each point, with the newest run's storms outlined.
- **Storms per hour table:** the number of separate rotating storms each run has in
  the region, hour by hour, to spot timing trends (earlier, later, more, fewer).
  Click an hour to jump there.

The **Map** switch picks what the runs are compared on: rotating storms (above), or the
low-CAPE tornado setup (below).

### Low-CAPE tornado setup

For high-shear, low-CAPE days, mostly in the cool season, when HRRR's rotation tracks and
the usual STP cut-offs stay quiet. Each run gets three levels, from its own forecast:

| Level | Needs, within 25 miles |
|---|---|
| Low | STP 0.2+ |
| Medium | STP 0.5+ and a storm (40+ dBZ) |
| High | STP 1+ and a storm |

plus some CAPE and 35+ kt of 0-6 km shear. The table shows each run's level per hour and
its **average area**: the share of the region at medium or high, over the hours all six
runs reach. From the oldest run up, that shows whether the forecast is building, steady or
backing off. A note appears when most of the setup has over 1000 J/kg of CAPE: then it
isn't a low-CAPE day.

Tested on the 12Z runs of 99 November-March days, 2019-2025, in the Ohio Valley, 6-15 hours
ahead: tornadoes were 23 times as frequent as average at high (1.5 % of the area) and 9
times at medium (1.3 %). Medium or high covered 2 % or more of the area on 43 of 54 tornado
days, but also on 24 of 45 days with an SPC tornado risk and no tornado. An index, not a
probability; the trend words have not been tested.

Each hour is the hour the storm tracks cover (HRRR stores the maximum updraft
helicity over the past hour); times in US Central and UTC. Regions: Plains, Midwest,
Iowa, Southern / Central / Northern Plains, Ohio Valley, Southeast. Palettes avoid
red/green contrasts.

## How it works

1. **Newest run:** the latest HRRR run whose 18-hour forecast is posted (about 1.5 hours
   after the run starts), plus the five runs before it.
2. **Field:** `MXUPHL` 2-5 km from the `wrfsfc` files: only that one message is
   downloaded per forecast hour (about 40 KB), via the `.idx` byte ranges.
3. **Storms:** patches of UH of 75 m2/s2 or more, at least two 3 km grid points;
   patches less than about 18 km apart count as one storm in the table.
4. **Low-CAPE setup:** seven surface fields per run and hour (CAPE, 0-1 km SRH, 0-6 km
   shear, 2 m temperature and dewpoint, composite reflectivity) on a 6 km grid. That's about
   9 MB an hour, 1 GB for a full set; `--no-lowcape` skips it.
5. **Agreement:** per run, all points within 40 km (25 miles) of a storm; then counted
   over the runs that reach that hour (00/06/12/18Z runs go to 48 hours, the others 18).

Checked on 2026-04-17 (tornadoes in Minnesota, Wisconsin, Iowa, Illinois, Missouri):
54 % of the 125 tornado reports lie within 40 km of a storm track of the 17Z run in the
same hour, against 22 % and 42 % an hour earlier or later, so the hour labels line up.

## Running it

GitHub Actions, on demand (the `HRRR Trends` workflow):

- **Once:** leave everything blank: the newest complete run and the five before it.
- **Keep updating:** set `hours` (up to 12): rebuilt whenever a new run is complete.
  Jobs longer than ~5 hours hand over to a fresh job by themselves.
- **A past day:** set `run` to the newest run to show, UTC, e.g. `2026-04-17T17`.

Locally:

```
pip install -r requirements.txt
python run.py                          # newest complete run, once
python run.py --run 2026-04-17T17      # a past day
python run.py --live --hours 6
```

The site is written to `docs/` (open it through a local web server, e.g.
`python -m http.server` in that folder). A full build takes well under a minute.

## Data

HRRR from the NOAA Open Data Dissemination program on AWS (`noaa-hrrr-bdp-pds`).
Map outlines: Natural Earth.
