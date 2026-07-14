#!/usr/bin/env python3
"""
Build the Ad Truck Route deliverable (index.html) for the Pinnacle +
screenshot ("AntGen" / Link Up Wireless) Florida stores.

Plan model (per Kyle's brief):
  - Every store gets TWO days of ad-truck presence.
  - ~4 hours per store per day, working the vicinity of the store
    (mobile billboard circling the trade area), not parked.
  - Two stores per field day (a 9a-1p / 2p-6p split), so each
    geographic pair runs for two consecutive days and both stores in
    the pair get their two 4-hour days.

Geocodes the 25 addresses via OpenStreetMap Nominatim at build time and
bakes the coordinates into a static index.html (Leaflet + OSM tiles) so
GitHub Pages just serves the file — no build step or API key on Pages.
"""
import json
import ssl
import time
import urllib.parse
import urllib.request

# This sandbox's Python has no CA bundle wired up (cert-verify fails even
# though the TLS handshake succeeds). Prefer certifi; fall back to an
# unverified context so build-time geocoding of public addresses works.
try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CTX = ssl._create_unverified_context()

# ── Store data ──────────────────────────────────────────────────────
# group: "Pinnacle" | "AntGen"  (AntGen = the updated screenshot list;
# real Link Up Wireless store codes carried in `code` for ops, contact
# email intentionally NOT published to the page).
# region drives the macro tour order; nearest-neighbor orders within.
REGION_ORDER = [
    "SW Florida",
    "Orlando",
    "Treasure Coast",
    "Palm Beach",
    "Broward",
    "Miami-Dade",
]

STORES = [
    # ── Pinnacle (14) ──
    {"group": "Pinnacle", "region": "SW Florida", "name": "Port Charlotte",
     "addr": "2605 Tamiami Trl, Port Charlotte, FL 33952"},
    {"group": "Pinnacle", "region": "SW Florida", "name": "North Fort Myers",
     "addr": "525 Pine Island Rd, North Fort Myers, FL 33903"},
    {"group": "Pinnacle", "region": "SW Florida", "name": "Lehigh Acres",
     "addr": "1310 Homestead Rd N, Lehigh Acres, FL 33936"},
    {"group": "Pinnacle", "region": "SW Florida", "name": "Estero",
     "addr": "19970 S Tamiami Trl, Estero, FL 33928"},
    {"group": "Pinnacle", "region": "Palm Beach", "name": "Riviera Beach",
     "addr": "31 E Blue Heron Blvd, Riviera Beach, FL 33404"},
    {"group": "Pinnacle", "region": "Palm Beach", "name": "Lake Worth",
     "addr": "3705 Lake Worth Rd, Lake Worth, FL 33461"},
    {"group": "Pinnacle", "region": "Palm Beach", "name": "WPB Okeechobee",
     "addr": "6901 Okeechobee Blvd, West Palm Beach, FL 33411"},
    {"group": "Pinnacle", "region": "Broward", "name": "Deerfield Beach",
     "addr": "1668 W Hillsboro Blvd, Deerfield Beach, FL 33442"},
    {"group": "Pinnacle", "region": "Broward", "name": "Pompano Beach",
     "addr": "15 S Pompano Pkwy, Pompano Beach, FL 33069"},
    {"group": "Pinnacle", "region": "Broward", "name": "Margate",
     "addr": "2452 N State Rd 7, Margate, FL 33063"},
    {"group": "Pinnacle", "region": "Broward", "name": "Fort Lauderdale",
     "addr": "1927 NW 9th Ave, Fort Lauderdale, FL 33311"},
    {"group": "Pinnacle", "region": "Miami-Dade", "name": "Miami Gardens",
     "addr": "6444 NW 186th St, Miami Gardens, FL 33015"},
    {"group": "Pinnacle", "region": "Miami-Dade", "name": "Miami North",
     "addr": "19902 NW 2nd Ave, Miami, FL 33169"},
    {"group": "Pinnacle", "region": "Miami-Dade", "name": "Miami Kendall",
     "addr": "7556 SW 117th Ave, Miami, FL 33183"},
    # ── AntGen / screenshot list (11) ──
    {"group": "AntGen", "region": "Broward", "name": "Coral Springs",
     "code": "T00331", "addr": "8019 W Sample Rd, Coral Springs, FL 33065"},
    {"group": "AntGen", "region": "Broward", "name": "Deerfield Beach (Dixie)",
     "code": "T00321", "addr": "4849 N Dixie Hwy, Deerfield Beach, FL 33064"},
    {"group": "AntGen", "region": "Broward", "name": "Fort Lauderdale (Davie)",
     "code": "T01026", "addr": "3670 Davie Blvd, Fort Lauderdale, FL 33312"},
    {"group": "AntGen", "region": "Broward", "name": "Lauderhill",
     "code": "T00629", "addr": "5560 W Oakland Park Blvd, Lauderhill, FL 33313"},
    {"group": "AntGen", "region": "Miami-Dade", "name": "Miami (Little Havana)",
     "code": "T01945", "addr": "789 NW 37th Ave, Miami, FL 33125"},
    {"group": "AntGen", "region": "Orlando", "name": "Orlando (Woolco)",
     "code": "T02519", "addr": "1720 Woolco Way, Orlando, FL 32822",
     "latlng": (28.4854, -81.3030)},  # OSM lacks Woolco Way; pin to 32822 (SE Orlando)
    {"group": "AntGen", "region": "Orlando", "name": "Orlando (Semoran)",
     "code": "T00255", "addr": "1418 N Semoran Blvd, Orlando, FL 32807"},
    {"group": "AntGen", "region": "Orlando", "name": "Orlando (E. Colonial)",
     "code": "T00250", "addr": "11241 E Colonial Dr, Orlando, FL 32817"},
    {"group": "AntGen", "region": "Orlando", "name": "Orlando (Hiawassee)",
     "code": "T00477", "addr": "2852 N Hiawassee Rd, Orlando, FL 32818"},
    {"group": "AntGen", "region": "Treasure Coast", "name": "Port St. Lucie",
     "code": "T00982", "addr": "1024 SE Port St Lucie Blvd, Port St. Lucie, FL 34952"},
    {"group": "AntGen", "region": "Miami-Dade", "name": "Sunny Isles Beach",
     "code": "T00652", "addr": "17014 Collins Ave, Sunny Isles Beach, FL 33160"},
]

# Fallback coords (city centroids) if a Nominatim lookup fails, so the
# map always renders. Address-level geocode overrides these when it hits.
CITY_FALLBACK = {
    "Port Charlotte": (26.9762, -82.0906), "North Fort Myers": (26.6740, -81.8926),
    "Lehigh Acres": (26.6120, -81.6248), "Estero": (26.4381, -81.8060),
    "Riviera Beach": (26.7757, -80.0581), "Lake Worth": (26.6018, -80.0850),
    "West Palm Beach": (26.7153, -80.1100), "Deerfield Beach": (26.3184, -80.1289),
    "Pompano Beach": (26.2379, -80.1248), "Margate": (26.2445, -80.2064),
    "Fort Lauderdale": (26.1224, -80.1373), "Miami Gardens": (25.9420, -80.2456),
    "Miami": (25.8, -80.25), "Coral Springs": (26.2712, -80.2706),
    "Lauderhill": (26.1403, -80.2134), "Orlando": (28.5383, -81.3792),
    "Port St. Lucie": (27.2730, -80.3582), "Sunny Isles Beach": (25.9290, -80.1226),
}


def _query(q):
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": q, "format": "json", "limit": 1, "countrycodes": "us"}
    )
    req = urllib.request.Request(url, headers={"User-Agent": "ignite-adtruck-route/1.0 (kyle@igniteproductions.co)"})
    with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as r:
        data = json.load(r)
    return (float(data[0]["lat"]), float(data[0]["lon"])) if data else None


def geocode(addr):
    """Try the full address; if OSM lacks that house number, retry at the
    street level (house number stripped) so same-city stores still land on
    distinct points instead of stacking on the city centroid."""
    hit = _query(addr)
    if hit:
        return hit
    # strip a leading house number from the first comma-segment
    parts = addr.split(",")
    street = parts[0].strip()
    toks = street.split(" ", 1)
    if toks and toks[0][:1].isdigit() and len(toks) > 1:
        street_only = ", ".join([toks[1]] + [p.strip() for p in parts[1:]])
        time.sleep(1.1)
        hit = _query(street_only)
        if hit:
            print("    (street-level)", street_only)
    return hit


def city_of(addr):
    # ".., City, FL 33xxx" -> City
    parts = [p.strip() for p in addr.split(",")]
    return parts[-2] if len(parts) >= 3 else parts[0]


def haversine(a, b):
    from math import radians, sin, cos, asin, sqrt
    lat1, lon1, lat2, lon2 = map(radians, [a[0], a[1], b[0], b[1]])
    d = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 3956 * asin(sqrt(d))  # miles


def nearest_neighbor(items, start_idx=0):
    """Order a list of stores (each has ('lat','lng')) by nearest-neighbor."""
    if not items:
        return []
    remaining = items[:]
    order = [remaining.pop(start_idx)]
    while remaining:
        last = (order[-1]["lat"], order[-1]["lng"])
        j = min(range(len(remaining)),
                key=lambda i: haversine(last, (remaining[i]["lat"], remaining[i]["lng"])))
        order.append(remaining.pop(j))
    return order


def osrm_route(ordered):
    """One OSRM call over the ordered stops → (legs, geometry, total_mi,
    total_min, ok). legs[i] = (miles, minutes) driving from ordered[i] to
    ordered[i+1]. geometry is a road-following [[lat,lng],...] polyline for
    the map. Falls back to straight-line (haversine x1.25 road factor,
    ~35 mph) if the public OSRM server is unreachable."""
    coords = ";".join(f"{s['lng']},{s['lat']}" for s in ordered)
    url = (
        f"https://router.project-osrm.org/route/v1/driving/{coords}"
        "?overview=full&geometries=geojson&steps=false&annotations=false"
    )
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": "ignite-adtruck-route/1.0"}
        )
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
            data = json.load(r)
        route = data["routes"][0]
        legs = [(lg["distance"] / 1609.34, lg["duration"] / 60.0)
                for lg in route["legs"]]
        geom = [[c[1], c[0]] for c in route["geometry"]["coordinates"]]
        print(f"  OSRM ok: {route['distance']/1609.34:.0f} mi total, "
              f"{len(legs)} legs")
        return legs, geom, route["distance"] / 1609.34, route["duration"] / 60.0, True
    except Exception as e:
        print("  OSRM failed -> straight-line estimate:", e)
        legs = []
        for i in range(len(ordered) - 1):
            mi = haversine(
                (ordered[i]["lat"], ordered[i]["lng"]),
                (ordered[i + 1]["lat"], ordered[i + 1]["lng"]),
            ) * 1.25
            legs.append((mi, mi / 35.0 * 60.0))
        geom = [[s["lat"], s["lng"]] for s in ordered]
        return legs, geom, sum(l[0] for l in legs), sum(l[1] for l in legs), False


def main():
    # 1. Geocode
    for s in STORES:
        if s.get("latlng"):
            s["lat"], s["lng"] = s["latlng"]
            print("  pinned", s["name"], "->", s["lat"], s["lng"])
            continue
        coords = None
        try:
            coords = geocode(s["addr"])
        except Exception as e:
            print("  geocode error", s["name"], e)
        if not coords:
            coords = CITY_FALLBACK.get(city_of(s["addr"]))
            print("  FALLBACK", s["name"], "->", coords)
        else:
            print("  ok", s["name"], "->", round(coords[0], 4), round(coords[1], 4))
        s["lat"], s["lng"] = coords
        time.sleep(1.1)  # Nominatim: be polite (1 req/sec)

    # 2. Region-clustered nearest-neighbor tour
    ordered = []
    for region in REGION_ORDER:
        grp = [s for s in STORES if s["region"] == region]
        # start each region from its northwest-most store for a natural snake
        start = min(range(len(grp)), key=lambda i: (grp[i]["lat"] * -1 + grp[i]["lng"]))
        ordered.extend(nearest_neighbor(grp, start))

    # 3. Pair consecutively; each pair runs 2 consecutive days.
    pairs = [ordered[i:i + 2] for i in range(0, len(ordered), 2)]
    days = []           # calendar day rows (each store visited)
    day_no = 0
    for pi, pair in enumerate(pairs):
        for _rep in range(2):     # two consecutive days per pair
            day_no += 1
            days.append({"day": day_no, "pair_index": pi, "stores": pair})

    # assign each store its two day numbers + visit order (for the map label)
    for i, s in enumerate(ordered):
        s["seq"] = i + 1
        s["days"] = [d["day"] for d in days if s in d["stores"]]

    # Driving legs (OSRM) between consecutive stops in tour order + a
    # road-following geometry for the map. ordered[i].leg_* = drive from
    # this store to the next in the sequence.
    legs, route_geom, total_mi, total_min, osrm_ok = osrm_route(ordered)
    for i, s in enumerate(ordered):
        if i < len(legs):
            s["leg_mi"], s["leg_min"] = legs[i]
        else:
            s["leg_mi"] = s["leg_min"] = None

    total_days = len(days)
    n_pinnacle = sum(1 for s in STORES if s["group"] == "Pinnacle")
    n_antgen = sum(1 for s in STORES if s["group"] == "AntGen")

    ctx = {
        "stores": STORES, "ordered": ordered, "days": days, "pairs": pairs,
        "total_stores": len(STORES), "total_days": total_days,
        "n_pinnacle": n_pinnacle, "n_antgen": n_antgen,
        "route_geom": route_geom, "total_mi": total_mi,
        "total_min": total_min, "osrm_ok": osrm_ok,
    }
    html = render(ctx)
    with open("index.html", "w") as f:
        f.write(html)
    print(f"\nWROTE index.html — {len(STORES)} stores, {total_days} route days "
          f"({len(pairs)} pairs), Pinnacle {n_pinnacle} / AntGen {n_antgen}")


# ── HTML rendering ──────────────────────────────────────────────────
PINNACLE = "#1e3a5f"
ANTGEN = "#c2680c"


def esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def hours_for(idx_in_day):
    return "9:00a – 1:00p" if idx_in_day == 0 else "2:00p – 6:00p"


def render(ctx):
    stores, days, ordered = ctx["stores"], ctx["days"], ctx["ordered"]

    # marker data for Leaflet
    markers = [{
        "lat": s["lat"], "lng": s["lng"], "name": s["name"], "group": s["group"],
        "addr": s["addr"], "seq": s["seq"], "days": s["days"],
        "code": s.get("code", ""),
    } for s in ordered]

    # ── day-by-day cards ──
    by_seq = {s["seq"]: s for s in ordered}

    def fmt_leg(mi, mn):
        if mi is None:
            return "—"
        return f"{mi:.1f} mi &middot; ~{int(round(mn))} min"

    day_cards = []
    # group the calendar into pairs (Day A / Day B share the same stores)
    for pi, pair in enumerate(ctx["pairs"]):
        d_start = pi * 2 + 1
        d_end = d_start + 1
        region = pair[0]["region"]
        rows = ""
        for j, s in enumerate(pair):
            color = PINNACLE if s["group"] == "Pinnacle" else ANTGEN
            code = f' &middot; <span class="mono">{esc(s["code"])}</span>' if s.get("code") else ""
            rows += f"""
          <tr>
            <td class="hrs mono">{hours_for(j)}</td>
            <td><span class="chip" style="background:{color}1a;color:{color};border-color:{color}55">{esc(s['group'])}</span></td>
            <td class="stname">{esc(s['name'])}<span class="code">{code}</span></td>
            <td class="addr">{esc(s['addr'])}</td>
          </tr>"""
        # drive legs: reposition INTO this pair (from the previous stop) +
        # the hop BETWEEN this pair's two stores (driven each of the 2 days).
        legs_html = ""
        prev = by_seq.get(pair[0]["seq"] - 1)
        if prev is not None and prev.get("leg_mi") is not None:
            legs_html += (
                f'<span class="leg"><span class="leg-ico">→</span>'
                f'Drive in from previous stop: <b>{fmt_leg(prev["leg_mi"], prev["leg_min"])}</b></span>'
            )
        if len(pair) == 2 and pair[0].get("leg_mi") is not None:
            legs_html += (
                f'<span class="leg"><span class="leg-ico">↔</span>'
                f'Between the two stops: <b>{fmt_leg(pair[0]["leg_mi"], pair[0]["leg_min"])}</b></span>'
            )
        meta = f'<div class="day-meta">{legs_html}</div>' if legs_html else ""
        day_cards.append(f"""
      <div class="day">
        <div class="day-head">
          <div class="day-when">
            <span class="day-num">Days {d_start}–{d_end}</span>
            <span class="day-region">{esc(region)}</span>
          </div>
          <span class="day-tag">2 consecutive days · {len(pair)} store{'s' if len(pair)>1 else ''}</span>
        </div>
        {meta}
        <table class="day-tbl">
          <thead><tr><th>Hours (each day)</th><th>Group</th><th>Store</th><th>Vicinity</th></tr></thead>
          <tbody>{rows}
          </tbody>
        </table>
      </div>""")

    # ── reference tables ──
    def ref_table(group, color):
        rows = ""
        for s in sorted([x for x in ordered if x["group"] == group], key=lambda x: x["seq"]):
            code = f'<span class="mono">{esc(s["code"])}</span>' if s.get("code") else "—"
            dd = "–".join(str(d) for d in s["days"])
            rows += f"""
          <tr>
            <td class="mono daycell">Days {dd}</td>
            <td>{esc(s['name'])}</td>
            <td class="addr">{esc(s['addr'])}</td>
            <td class="mono">{code}</td>
          </tr>"""
        return f"""
      <div class="ref">
        <h3><span class="dot" style="background:{color}"></span>{esc(group)} Stores
          <span class="count">{sum(1 for x in ordered if x['group']==group)}</span></h3>
        <table class="ref-tbl">
          <thead><tr><th>Schedule</th><th>Store</th><th>Address</th><th>Store #</th></tr></thead>
          <tbody>{rows}
          </tbody>
        </table>
      </div>"""

    stat = lambda big, lbl, cls="": f'<div class="stat"><div class="big {cls}">{big}</div><div class="lbl">{lbl}</div></div>'

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ad Truck Route — Pinnacle + AntGen (Florida)</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<style>
  :root {{
    --ink:#16181d; --muted:#6b7280; --line:#e6e8ec; --bg:#ffffff; --panel:#f7f8fa;
    --pinnacle:{PINNACLE}; --antgen:{ANTGEN}; --accent:#1f7a4d;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--panel); color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    font-size:15px; line-height:1.5; -webkit-font-smoothing:antialiased; }}
  .wrap {{ max-width:1000px; margin:0 auto; padding:0 20px 80px; }}
  .mono {{ font-family:"SF Mono",ui-monospace,Menlo,Consolas,monospace; }}
  header.hero {{ padding:56px 0 28px; }}
  .eyebrow {{ font-size:11px; letter-spacing:.22em; text-transform:uppercase; color:var(--muted); font-weight:600; }}
  h1 {{ font-size:40px; letter-spacing:-.02em; margin:8px 0 6px; font-weight:800; }}
  .sub {{ color:var(--muted); font-size:16px; margin:0; }}
  .stats {{ display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin:28px 0 8px; }}
  .stat {{ background:var(--bg); border:1px solid var(--line); border-radius:12px; padding:18px 16px; text-align:center; }}
  .stat .big {{ font-size:34px; font-weight:800; letter-spacing:-.02em; font-variant-numeric:tabular-nums; }}
  .stat .big.accent {{ color:var(--accent); }}
  .stat .lbl {{ font-size:11px; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); margin-top:4px; }}
  section {{ background:var(--bg); border:1px solid var(--line); border-radius:16px; padding:26px 26px 30px; margin-top:22px; }}
  h2 {{ font-size:22px; margin:0 0 4px; letter-spacing:-.01em; }}
  .lede {{ color:var(--muted); margin:0 0 18px; font-size:14px; }}
  #map {{ height:520px; border-radius:12px; border:1px solid var(--line); z-index:0; }}
  .legend {{ display:flex; gap:18px; flex-wrap:wrap; margin-top:14px; font-size:13px; color:var(--muted); }}
  .legend span {{ display:inline-flex; align-items:center; gap:7px; }}
  .dot {{ width:12px; height:12px; border-radius:50%; display:inline-block; }}
  .day {{ border:1px solid var(--line); border-radius:12px; margin-bottom:14px; overflow:hidden; }}
  .day-head {{ display:flex; align-items:center; justify-content:space-between; gap:12px;
    padding:12px 16px; background:var(--panel); border-bottom:1px solid var(--line); flex-wrap:wrap; }}
  .day-when {{ display:flex; align-items:baseline; gap:12px; }}
  .day-num {{ font-weight:800; font-size:16px; }}
  .day-region {{ color:var(--muted); font-size:13px; }}
  .day-tag {{ font-size:11px; letter-spacing:.06em; text-transform:uppercase; color:var(--muted); }}
  .day-meta {{ display:flex; flex-wrap:wrap; gap:8px 20px; padding:10px 16px;
    background:#fbfcfd; border-bottom:1px solid var(--line); }}
  .leg {{ font-size:12.5px; color:var(--muted); display:inline-flex; align-items:center; gap:7px; }}
  .leg b {{ color:var(--ink); font-weight:700; font-variant-numeric:tabular-nums; }}
  .leg-ico {{ display:inline-flex; width:18px; height:18px; align-items:center;
    justify-content:center; border-radius:5px; background:var(--panel); color:var(--accent);
    font-weight:700; font-size:12px; }}
  table {{ width:100%; border-collapse:collapse; }}
  .day-tbl th, .ref-tbl th {{ text-align:left; font-size:11px; letter-spacing:.06em; text-transform:uppercase;
    color:var(--muted); font-weight:600; padding:9px 16px; border-bottom:1px solid var(--line); }}
  .day-tbl td {{ padding:11px 16px; border-bottom:1px solid var(--line); vertical-align:top; font-size:14px; }}
  .day-tbl tr:last-child td {{ border-bottom:none; }}
  .hrs {{ white-space:nowrap; color:var(--muted); width:120px; }}
  .stname {{ font-weight:600; }}
  .code {{ color:var(--muted); font-weight:400; }}
  .addr {{ color:var(--muted); font-size:13px; }}
  .chip {{ display:inline-block; font-size:11px; font-weight:700; letter-spacing:.03em; padding:2px 9px;
    border-radius:999px; border:1px solid; white-space:nowrap; }}
  .ref {{ margin-top:22px; }}
  .ref:first-child {{ margin-top:0; }}
  .ref h3 {{ display:flex; align-items:center; gap:9px; font-size:15px; margin:0 0 10px; }}
  .ref h3 .count {{ margin-left:auto; color:var(--muted); font-weight:600; font-size:13px; }}
  .ref-tbl td {{ padding:9px 16px; border-bottom:1px solid var(--line); font-size:13px; }}
  .ref-tbl tr:last-child td {{ border-bottom:none; }}
  .daycell {{ white-space:nowrap; color:var(--accent); }}
  .note {{ color:var(--muted); font-size:12.5px; margin-top:18px; line-height:1.6; }}
  footer {{ text-align:center; color:var(--muted); font-size:12px; padding:34px 0 0; }}
  @media (max-width:720px) {{
    .stats {{ grid-template-columns:repeat(2,1fr); }}
    h1 {{ font-size:30px; }}
    .day-tbl .addr, .ref-tbl .addr {{ display:none; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <div class="eyebrow">Ignite Productions &middot; Mobile Marketing Tour</div>
    <h1>Ad Truck Route</h1>
    <p class="sub">Pinnacle + AntGen Stores &mdash; Florida &middot; two days at every location</p>
    <div class="stats">
      {stat(ctx['total_stores'], 'total stores')}
      {stat(ctx['total_days'], 'route days')}
      {stat('2', 'days / store', 'accent')}
      {stat('4 hr', 'per store / day')}
    </div>
  </header>

  <section>
    <h2>Florida Overview</h2>
    <p class="lede">Every store on the tour, color-coded by group. The line follows the driving
      route between stops (numbered in travel order); each stop is worked for two full days.
      Tap a pin for its address and scheduled days.</p>
    <div id="map"></div>
    <div class="legend">
      <span><span class="dot" style="background:var(--pinnacle)"></span>Pinnacle &middot; {ctx['n_pinnacle']} stores</span>
      <span><span class="dot" style="background:var(--antgen)"></span>AntGen &middot; {ctx['n_antgen']} stores</span>
      <span><span class="dot" style="background:#5a6270"></span>Driving route</span>
    </div>
  </section>

  <section>
    <h2>Day-by-Day Schedule</h2>
    <p class="lede">Two stores per field day; each geographic pair runs two consecutive days, with
      the truck working the vicinity of each store ~4 hours per day (9a–1p / 2p–6p). Drive legs are
      {'live driving distances via OpenStreetMap routing' if ctx['osrm_ok'] else 'straight-line estimates'}
      &mdash; end-to-end the route covers <b>~{ctx['total_mi']:,.0f} mi</b>
      (~{ctx['total_min'] / 60:.1f} hrs driving) for one full pass. Confirm in Google Maps before
      locking the calendar.</p>
    {''.join(day_cards)}
    <p class="note">Model: 2 stores per field day &times; two consecutive days = each store receives
      two 4-hour vicinity sessions. {ctx['total_stores']} stores &rarr; {ctx['total_days']} truck days.
      Add ~30 min per stop for setup/teardown; the last group runs solo where the count is odd.</p>
  </section>

  <section>
    <h2>Store Reference List</h2>
    <p class="lede">All {ctx['total_stores']} stores, grouped by owner and sequenced by travel order.</p>
    {ref_table('Pinnacle', PINNACLE)}
    {ref_table('AntGen', ANTGEN)}
  </section>

  <footer>
    Prepared by Ignite Productions &middot; Proposed schedule, subject to confirmation.
    Distances &amp; times are planning estimates.
  </footer>
</div>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
  var MARKERS = {json.dumps(markers)};
  var ROUTE = {json.dumps(ctx["route_geom"])};
  var PIN = "{PINNACLE}", ANT = "{ANTGEN}";
  // Hand-tuned statewide view frames all 25 stops (lat 25.7–28.6, lng
  // -82.1 to -80.0) at any width — the deterministic base. fitBounds below
  // refines it on wide viewports.
  var map = L.map('map', {{ scrollWheelZoom:false }}).setView([27.0, -81.15], 7);
  L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
    maxZoom: 18, attribution: '&copy; OpenStreetMap'
  }}).addTo(map);
  L.polyline(ROUTE, {{ color:'#5a6270', weight:3, opacity:.6 }}).addTo(map);
  var pts = [];
  MARKERS.forEach(function(m) {{
    var c = m.group === 'Pinnacle' ? PIN : ANT;
    var icon = L.divIcon({{
      className:'', iconSize:[26,26], iconAnchor:[13,13],
      html:'<div style="width:26px;height:26px;border-radius:50%;background:'+c+
           ';color:#fff;font:700 11px/26px -apple-system,sans-serif;text-align:center;'+
           'border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.35)">'+m.seq+'</div>'
    }});
    var days = m.days.join('&ndash;');
    var code = m.code ? '<br><span style="color:#888">'+m.code+'</span>' : '';
    L.marker([m.lat,m.lng],{{icon:icon}}).addTo(map)
      .bindPopup('<b>'+m.name+'</b><br>'+m.addr+'<br><b>Days '+days+'</b> &middot; '+m.group+code);
    pts.push([m.lat,m.lng]);
  }});
  // Frame all of Florida. invalidateSize + maxZoom guard against Leaflet
  // computing a max-zoom fit when the container size isn't settled yet.
  var bounds = L.latLngBounds(pts);
  function frame() {{
    map.invalidateSize();
    // Refine to a tight fit ONLY on a genuinely wide container. On narrow /
    // not-yet-laid-out containers Leaflet would max the zoom, so we leave the
    // deterministic statewide setView() in place there.
    if (map.getSize().x > 500) map.fitBounds(bounds, {{ padding:[30,30], maxZoom:9 }});
  }}
  window.addEventListener('load', function() {{ setTimeout(frame, 400); }});
  if (window.ResizeObserver) new ResizeObserver(function() {{ setTimeout(frame, 120); }}).observe(document.getElementById('map'));
</script>
</body>
</html>"""


if __name__ == "__main__":
    main()
