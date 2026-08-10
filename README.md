# Ad Truck Route — Pinnacle + AntGen (Florida)

Client-facing proposal for a mobile ad-truck (rolling billboard) tour across
25 Florida stores — 14 Pinnacle + 11 AntGen (updated store list).

**Live page:** https://kyle915.github.io/ad-truck-route/

## Plan model
- **Two days** of ad-truck presence at **every** store.
- **~4 hours per store per day**, working the vicinity of the store
  (the truck circles the trade area; it is not parked).
- **2 stores per field day** (11a–2p / 3–6p), so each geographic pair runs
  two consecutive days and both stores get their two 4-hour sessions.
- 25 stores → **26 truck days** (13 pairs).

## Regenerate
```
python3 build.py
```
`build.py` holds the store list, geocodes each address via OpenStreetMap
Nominatim, clusters them region-by-region with a nearest-neighbor tour,
builds the day-by-day schedule, and writes a self-contained `index.html`
(Leaflet + OSM tiles). Coordinates are baked into the HTML, so GitHub Pages
just serves the file — no build step or API key on Pages.

To change density (e.g. 1 store/day), days-per-store, or the store list,
edit `STORES` / the pairing logic in `build.py` and re-run.
