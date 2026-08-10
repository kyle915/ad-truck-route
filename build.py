#!/usr/bin/env python3
"""
Build the Ad Truck Route deliverable (index.html) for the Pinnacle +
screenshot ("AntGen" / Link Up Wireless) Florida stores.

Plan model (per Kyle's brief):
  - Field days run on WEEKENDS ONLY — Friday + Saturday.
  - Two stores per field day, back-to-back, each a 3-hour vicinity
    session (mobile billboard circling the trade area, not parked):
    First session 12:00-3:00 PM, Second session 3:00-6:00 PM.
  - Stores are grouped two-per-day by geography (the two must be close
    enough to swing the truck from one trade area to the next at 3pm).
  - Days sequence Fri, Sat, Fri, Sat... across as many weekends as the
    store count needs (4 stores per weekend). Run as many or as few
    weekends as desired.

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
    "Palm Beach",
    "Broward",
    "Miami-Dade",
]

STORES = [
    # ── Pinnacle (12) ──
    {"group": "Pinnacle", "region": "SW Florida", "name": "Port Charlotte",
     "addr": "2605 Tamiami Trl, Port Charlotte, FL 33952"},
    {"group": "Pinnacle", "region": "SW Florida", "name": "North Fort Myers",
     "addr": "525 Pine Island Rd, North Fort Myers, FL 33903"},
    {"group": "Pinnacle", "region": "SW Florida", "name": "Lehigh Acres",
     "addr": "1310 Homestead Rd N, Lehigh Acres, FL 33936"},
    {"group": "Pinnacle", "region": "SW Florida", "name": "Estero",
     "addr": "19970 S Tamiami Trl, Estero, FL 33928"},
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
    # ── AntGen (10 — client's confirmed door list) ──
    {"group": "AntGen", "region": "Broward", "name": "Coral Springs",
     "code": "T00331", "addr": "8019 W Sample Rd, Coral Springs, FL 33065"},
    {"group": "AntGen", "region": "Broward", "name": "Deerfield Beach (Dixie)",
     "code": "T00321", "addr": "4849 N Dixie Hwy, Deerfield Beach, FL 33064"},
    {"group": "AntGen", "region": "Broward", "name": "Fort Lauderdale (Davie)",
     "code": "T01026", "addr": "3670 Davie Blvd, Fort Lauderdale, FL 33312"},
    {"group": "AntGen", "region": "Broward", "name": "Lauderhill",
     "code": "T00629", "addr": "5560 W Oakland Park Blvd, Lauderhill, FL 33313"},
    {"group": "AntGen", "region": "Orlando", "name": "Orlando (Chickasaw)",
     "code": "T00690", "addr": "2224 South Chickasaw Trail, Orlando, FL 32825"},
    {"group": "AntGen", "region": "Orlando", "name": "Orlando (Semoran)",
     "code": "T00255", "addr": "1418 N Semoran Blvd, Orlando, FL 32807"},
    {"group": "AntGen", "region": "Orlando", "name": "Orlando (E. Colonial)",
     "code": "T00250", "addr": "11241 E Colonial Dr, Orlando, FL 32817"},
    {"group": "AntGen", "region": "Orlando", "name": "Orlando (Hiawassee)",
     "code": "T00477", "addr": "2852 N Hiawassee Rd, Orlando, FL 32818"},
    {"group": "AntGen", "region": "Miami-Dade", "name": "Sunny Isles Beach",
     "code": "T00652", "addr": "17014 Collins Ave, Sunny Isles Beach, FL 33160"},
    {"group": "AntGen", "region": "Broward", "name": "Pembroke Pines (Pembroke Rd)",
     "code": "T02678", "addr": "6811 Pembroke Road, Pembroke Pines, FL 33023"},
]

# AntGen's dealer-confirmed dates and time windows, keyed by store code.
#
# These are FACTS, not suggestions: the dealer agreed them, so they pin the
# day and the hours. Everything else on the calendar is built around them —
# a dated day takes one nearby Pinnacle store in whatever half of the day
# AntGen left open, and Pinnacle stores that don't fit get flagged rather
# than quietly dropped.
#
# Windows are free text because AntGen doesn't use one grid: Chickasaw wants
# 11-2 and Semoran wants 3:30-6:30, neither of which the old two-slot model
# (12-3 / 3-6) could express at all.
SCHEDULE = {
    "T00690": {"date": "Friday, August 14",    "window": "11:00 AM – 2:00 PM",  "sort": 11.0},
    "T00477": {"date": "Friday, August 14",    "window": "3:00 – 6:00 PM",      "sort": 15.0},
    "T00250": {"date": "Saturday, August 15",  "window": "11:00 AM – 2:00 PM",  "sort": 11.0},
    "T00255": {"date": "Saturday, August 15",  "window": "3:00 – 6:00 PM",      "sort": 15.0},
    "T00331": {"date": "Friday, August 21",    "window": "3:00 – 6:00 PM",      "sort": 15.0},
    "T00321": {"date": "Saturday, August 22",  "window": "3:00 – 6:00 PM",      "sort": 15.0},
    "T01026": {"date": "Saturday, August 29",  "window": "11:00 AM – 2:00 PM",  "sort": 11.0},
    "T00629": {"date": "Saturday, August 29",  "window": "3:00 – 6:00 PM",      "sort": 15.0},
    "T02678": {"date": "Friday, September 4",  "window": "11:00 AM – 2:00 PM",  "sort": 11.0},
    "T00652": {"date": "Friday, September 4",  "window": "3:00 – 6:00 PM",      "sort": 15.0},
}

# Date order for the calendar (dict order is insertion order, but be explicit).
SCHEDULE_DATES = [
    "Friday, August 14", "Saturday, August 15", "Friday, August 21",
    "Saturday, August 22", "Saturday, August 29", "Friday, September 4",
]

# Pinnacle has no dealer constraint, so its days take the earliest Fri/Sat
# slots available — INCLUDING dates AntGen already occupies. More than one
# truck runs per date; each truck works two stores. So a Pinnacle pair on
# Aug 14 is a second truck alongside the Orlando AntGen truck, not a clash.
PINNACLE_DATES = [
    "Friday, August 14", "Saturday, August 15", "Friday, August 21",
    "Saturday, August 22", "Friday, August 28",
]

# Real calendar dates, so days sort chronologically not by dict order.
DATE_ORDER = {
    "Friday, August 14": 20260814, "Saturday, August 15": 20260815,
    "Friday, August 21": 20260821, "Saturday, August 22": 20260822,
    "Friday, August 28": 20260828, "Saturday, August 29": 20260829,
    "Friday, September 4": 20260904,
}

# The free half of a dated day, when AntGen only booked one session.
OPEN_SLOTS = {
    "Friday, August 21":   {"window": "11:00 AM – 2:00 PM", "sort": 11.0},
    "Saturday, August 22": {"window": "11:00 AM – 2:00 PM", "sort": 11.0},
}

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
    "Pembroke Pines": (26.0128, -80.3131),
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
        if not grp:
            continue  # region has no stores in the current roster — skip
        # start each region from its northwest-most store for a natural snake
        start = min(range(len(grp)), key=lambda i: (grp[i]["lat"] * -1 + grp[i]["lng"]))
        ordered.extend(nearest_neighbor(grp, start))

    # 3. Visit order + driving legs (OSRM) BEFORE pairing, so pairing can
    #    respect the real drive time between stores. ordered[i].leg_* = drive
    #    from this store to the next in the sequence.
    for i, s in enumerate(ordered):
        s["seq"] = i + 1
    legs, route_geom, total_mi, total_min, osrm_ok = osrm_route(ordered)
    for i, s in enumerate(ordered):
        s["leg_mi"], s["leg_min"] = legs[i] if i < len(legs) else (None, None)

    # 4. Pair two adjacent stores into one day ONLY when the drive between
    #    them is short enough to work both in a day (<= MAX_PAIR_MIN). Two
    #    stores farther apart can't be done together — the second store
    #    falls out as a flagged ONE-OFF (standalone). Each group runs two
    #    consecutive days (each store still gets its two 4-hour days).
    MAX_PAIR_MIN = 45

    # 4. Build the calendar around AntGen's confirmed dates.
    #
    #    Two stores per day. A dated day is anchored by its AntGen store(s);
    #    where AntGen booked only one session, the nearest unused Pinnacle
    #    store fills the other half. Pinnacle stores that don't fit a dated
    #    day pair among themselves into undated "any weekend" days, so the
    #    leftover is visible instead of silently dropped.
    by_code = {s2.get("code"): s2 for s2 in ordered if s2.get("code")}
    for code, info in SCHEDULE.items():
        st = by_code.get(code)
        if st is None:
            print(f"  !! SCHEDULE references unknown store code {code}")
            continue
        st["date"], st["window"], st["slot_sort"] = info["date"], info["window"], info["sort"]

    used = set()
    groups = []
    for date in SCHEDULE_DATES:
        day = [s2 for s2 in ordered if s2.get("date") == date]
        for s2 in day:
            used.add(id(s2))
        slot = OPEN_SLOTS.get(date)
        if slot and len(day) < 2:
            # nearest Pinnacle by straight-line distance to the anchor store
            anchor_st = day[0]
            cands = [s2 for s2 in ordered
                     if s2["group"] == "Pinnacle" and id(s2) not in used]
            if cands:
                pick = min(cands, key=lambda c: haversine(
                    (anchor_st["lat"], anchor_st["lng"]), (c["lat"], c["lng"])))
                pick["date"] = date
                pick["window"] = slot["window"]
                pick["slot_sort"] = slot["sort"]
                used.add(id(pick))
                day.append(pick)
        day.sort(key=lambda s2: s2.get("slot_sort", 99))
        groups.append(day)

    # Remaining Pinnacle stores -> their own truck-days on the earliest
    # Fri/Sat slots, running in PARALLEL with AntGen where dates overlap.
    leftover = [s2 for s2 in ordered if id(s2) not in used]
    i, di = 0, 0
    while i < len(leftover):
        pair = leftover[i:i + 2]
        i += 2
        date = PINNACLE_DATES[di] if di < len(PINNACLE_DATES) else None
        di += 1
        for j, s2 in enumerate(pair):
            s2["window"] = "11:00 AM – 2:00 PM" if j == 0 else "3:00 – 6:00 PM"
            s2["date"] = date
        groups.append(pair)

    # Chronological, then number the trucks working each date.
    groups.sort(key=lambda g: (DATE_ORDER.get(g[0].get("date"), 99999999),
                               0 if g[0]["group"] == "AntGen" else 1))
    per_date = {}
    for g in groups:
        d = g[0].get("date")
        per_date[d] = per_date.get(d, 0) + 1
        for s2 in g:
            s2["truck"] = per_date[d]
    trucks_per_date = dict(per_date)
    multi = {d: n for d, n in trucks_per_date.items() if n > 1}
    print("  dates running >1 truck:", multi if multi else "none")

    n_scheduled_days = len(SCHEDULE_DATES)
    n_gap_stores = len(leftover)
    print(f"  dated days: {n_scheduled_days} (AntGen-anchored)  "
          f"unscheduled stores -> {n_gap_stores} in {len(groups) - n_scheduled_days} "
          f"'any weekend' day(s)")

    days = []
    for gi, g in enumerate(groups):
        day_no = gi + 1
        days.append({
            "day": day_no, "group_index": gi, "stores": g,
            "weekend": weekend_of(day_no), "weekday": weekday_of(day_no),
            "date": g[0].get("date"),
        })
    for s2 in ordered:
        s2["days"] = [d["day"] for d in days if s2 in d["stores"]]

    total_days = len(days)
    n_weekends = (total_days + 1) // 2
    n_paired = sum(1 for g in groups if len(g) == 2)
    n_oneoff = sum(1 for g in groups if len(g) == 1)
    print(f"  groups: {len(groups)} ({n_paired} paired, {n_oneoff} solo) "
          f"-> {total_days} field days / {n_weekends} weekends "
          f"(pair threshold {MAX_PAIR_MIN} min)")
    n_pinnacle = sum(1 for s in STORES if s["group"] == "Pinnacle")
    n_antgen = sum(1 for s in STORES if s["group"] == "AntGen")

    ctx = {
        "stores": STORES, "ordered": ordered, "days": days, "groups": groups,
        "total_stores": len(STORES), "total_days": total_days,
        "n_weekends": n_weekends,
        "n_pinnacle": n_pinnacle, "n_antgen": n_antgen,
        "route_geom": route_geom, "total_mi": total_mi,
        "total_min": total_min, "osrm_ok": osrm_ok,
        "n_oneoff": n_oneoff, "n_paired": n_paired, "max_pair_min": MAX_PAIR_MIN,
    }
    html = render(ctx)
    with open("index.html", "w") as f:
        f.write(html)
    print(f"\nWROTE index.html — {len(STORES)} stores, {total_days} field days "
          f"/ {n_weekends} weekends ({n_paired} paired, {n_oneoff} solo), "
          f"Pinnacle {n_pinnacle} / AntGen {n_antgen}")

    write_schedule(groups)


# ── Spreadsheet export ──────────────────────────────────────────────
# Written from the same `groups` the page renders, so the sheet and the site
# can never disagree. Emits both an .xlsx (formatted) and a .tsv (paste
# straight into Google Sheets without an import step).
SHEET_COLS = [
    ("Date", 22), ("Truck", 7), ("Session", 20), ("Group", 10),
    ("Store", 30), ("Store #", 10), ("Address", 46), ("Region", 14),
]


def _schedule_rows(groups):
    for g in groups:
        for s in g:
            yield [
                s.get("date") or "TBD",
                f"Truck {s.get('truck', 1)}",
                s.get("window") or "",
                s["group"],
                s["name"],
                s.get("code") or "",
                s["addr"],
                s.get("region") or "",
            ]


def write_schedule(groups):
    rows = list(_schedule_rows(groups))

    with open("schedule.tsv", "w") as f:
        f.write("\t".join(c for c, _ in SHEET_COLS) + "\n")
        for r in rows:
            f.write("\t".join(str(c) for c in r) + "\n")

    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        print("WROTE schedule.tsv  (openpyxl missing — no .xlsx)")
        return

    wb = Workbook()
    ws = wb.active
    ws.title = "Ad Truck Schedule"

    head_fill = PatternFill("solid", fgColor="1E3A5F")
    head_font = Font(bold=True, color="FFFFFF", size=11)
    band = PatternFill("solid", fgColor="F2F5F8")
    thin = Side(style="thin", color="D8DEE5")
    edge = Side(style="medium", color="9AA7B4")

    ws.append([c for c, _ in SHEET_COLS])
    for i in range(1, len(SHEET_COLS) + 1):
        c = ws.cell(row=1, column=i)
        c.fill, c.font = head_fill, head_font
        c.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 22

    # Shade alternate DAYS, not alternate rows, so each day's two stores read
    # as one block. A day = one truck's pair, which is exactly one `groups`
    # entry, so flip the band per group rather than per row.
    r = 2
    for gi, g in enumerate(groups):
        for s in g:
            row = next(_schedule_rows([[s]]))
            for i, val in enumerate(row, start=1):
                c = ws.cell(row=r, column=i, value=val)
                c.border = Border(left=thin, right=thin, top=thin, bottom=thin)
                c.alignment = Alignment(vertical="center", wrap_text=(i == 7))
                if gi % 2:
                    c.fill = band
            ws.cell(row=r, column=4).font = Font(
                bold=True, color="1E3A5F" if s["group"] == "Pinnacle" else "C2680C"
            )
            r += 1
        # rule under each day so the pairs are visually separated
        for i in range(1, len(SHEET_COLS) + 1):
            cur = ws.cell(row=r - 1, column=i)
            cur.border = Border(left=thin, right=thin, top=thin, bottom=edge)

    for i, (_, w) in enumerate(SHEET_COLS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(SHEET_COLS))}{r - 1}"

    wb.save("schedule.xlsx")
    print(f"WROTE schedule.xlsx + schedule.tsv — {len(rows)} stops")


# ── HTML rendering ──────────────────────────────────────────────────
PINNACLE = "#1e3a5f"
ANTGEN = "#c2680c"


def esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def hours_for(idx_in_day):
    return "11:00 AM – 2:00 PM" if idx_in_day == 0 else "3:00 – 6:00 PM"


# Friday / Saturday sequencing: field day N (1-based) → weekend + weekday.
def weekend_of(day_no):
    return (day_no - 1) // 2 + 1


def weekday_of(day_no):
    return "Friday" if day_no % 2 == 1 else "Saturday"


def when_label(day_no):
    return f"Weekend {weekend_of(day_no)} · {weekday_of(day_no)}"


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
    max_pair = ctx["max_pair_min"]
    for gi, group in enumerate(ctx["groups"]):
        day_no = gi + 1
        _d = group[0].get("date")
        _t = group[0].get("truck", 1)
        # literal middot, not the entity: `when` goes through esc(),
        # which would turn &middot; into a visible "&middot;".
        when = (f"{_d} \u00b7 Truck {_t}" if _d
                else when_label(day_no) + " &middot; any weekend (TBD)")
        region = group[0]["region"]
        oneoff = len(group) == 1
        rows = ""
        for j, s in enumerate(group):
            color = PINNACLE if s["group"] == "Pinnacle" else ANTGEN
            code = f' &middot; <span class="mono">{esc(s["code"])}</span>' if s.get("code") else ""
            rows += f"""
          <tr>
            <td class="hrs mono">{s.get("window") or hours_for(j)}</td>
            <td><span class="chip" style="background:{color}1a;color:{color};border-color:{color}55">{esc(s['group'])}</span></td>
            <td class="stname">{esc(s['name'])}<span class="code">{code}</span></td>
            <td class="addr">{esc(s['addr'])}</td>
          </tr>"""
        # Only the same-day hop between the two stores is shown — each truck
        # starts on-site at its first store, so there's no reposition drive
        # to account for. `prev` is still used below for the one-off reason.
        prev = by_seq.get(group[0]["seq"] - 1)
        legs_html = ""
        if not oneoff and group[0].get("leg_mi") is not None:
            legs_html += (
                f'<span class="leg"><span class="leg-ico">↔</span>'
                f'Between the two stops: <b>{fmt_leg(group[0]["leg_mi"], group[0]["leg_min"])}</b></span>'
            )
        meta = f'<div class="day-meta">{legs_html}</div>' if legs_html else ""

        # solo explanation: why this store runs alone (only the 12-3 session
        # filled; the 3-6 slot is open to pair a nearby store or extend hours).
        oneoff_banner = ""
        if oneoff:
            nxt_min = group[0].get("leg_min")
            prev_min = prev.get("leg_min") if prev else None
            cand = [x for x in (nxt_min, prev_min) if x is not None]
            nearest = min(cand) if cand else None
            if nearest is not None and nearest > max_pair:
                why = (f"Nearest store is ~{int(round(nearest))} min away — beyond the "
                       f"{max_pair}-min pairing window, so it runs alone.")
            else:
                why = ("No adjacent stop left to pair within the "
                       f"{max_pair}-min window.")
            oneoff_banner = (f'<div class="oneoff-note"><b>Solo store.</b> {why} '
                             f'Runs the 12–3 session; the 3–6 slot is open (add a nearby '
                             f'store or extend to a full day).</div>')

        tag = ('<span class="day-tag tag-oneoff">Solo store</span>' if oneoff
               else '<span class="day-tag">2 stores &middot; back-to-back</span>')
        day_cards.append(f"""
      <div class="day">
        <div class="day-head">
          <div class="day-when">
            <span class="day-num">Field Day {day_no}</span>
            <span class="day-region">{esc(when)} &middot; {esc(region)}</span>
          </div>
          {tag}
        </div>
        {oneoff_banner}
        {meta}
        <table class="day-tbl">
          <thead><tr><th>Session</th><th>Group</th><th>Store</th><th>Vicinity</th></tr></thead>
          <tbody>{rows}
          </tbody>
        </table>
      </div>""")

    # ── reference tables ──
    def ref_table(group, color):
        rows = ""
        for s in sorted([x for x in ordered if x["group"] == group], key=lambda x: x["seq"]):
            code = f'<span class="mono">{esc(s["code"])}</span>' if s.get("code") else "—"
            d0 = s["days"][0] if s.get("days") else None
            sched = (f"Day {d0} &middot; W{weekend_of(d0)} {weekday_of(d0)[:3]}"
                     if d0 else "—")
            rows += f"""
          <tr>
            <td class="mono daycell">{sched}</td>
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

    n_oneoff = ctx["n_oneoff"]
    oneoff_note = (
        f"<b>{n_oneoff} store{'s' if n_oneoff != 1 else ''}</b> sit farther than "
        f"{ctx['max_pair_min']} min from any neighbor and are flagged below as solo stores "
        f"(one 12–3 session; the 3–6 slot stays open)."
        if n_oneoff else "Every store pairs cleanly within that window."
    )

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
  .stats {{ display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin:28px 0 8px; }}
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
  .tag-oneoff {{ color:#b45309; background:#fff7ed; border:1px solid #fdba74; border-radius:999px;
    padding:2px 10px; font-weight:700; text-transform:none; letter-spacing:0; }}
  .oneoff-note {{ padding:10px 16px; background:#fff7ed; border-bottom:1px solid var(--line);
    font-size:12.5px; color:#9a3412; }}
  .oneoff-note b {{ color:#b45309; }}
  .stat .big.warn {{ color:#b45309; }}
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
    <p class="sub">Pinnacle + AntGen Stores &mdash; Florida &middot; Friday + Saturday weekends</p>
    <div class="stats">
      {stat(ctx['total_stores'], 'total stores')}
      {stat(ctx['total_days'], 'field days')}
      {stat(ctx['n_weekends'], 'weekends', 'accent')}
      {stat('3 hr', 'per store')}
      {stat(ctx['n_oneoff'], 'solo days', 'warn' if ctx['n_oneoff'] else '')}
    </div>
  </header>

  <section>
    <h2>Florida Overview</h2>
    <p class="lede">Every store on the tour, color-coded by group and numbered in visit order.
      Stops are grouped two-per-day by geography. Tap a pin for its address and field day.</p>
    <div id="map"></div>
    <div class="legend">
      <span><span class="dot" style="background:var(--pinnacle)"></span>Pinnacle &middot; {ctx['n_pinnacle']} stores</span>
      <span><span class="dot" style="background:var(--antgen)"></span>AntGen &middot; {ctx['n_antgen']} stores</span>
      <span><span class="dot" style="background:#5a6270"></span>Visit order</span>
    </div>
  </section>

  <section>
    <h2>Day-by-Day Schedule</h2>
    <p class="lede">Each field day runs two stores back-to-back &mdash; <b>12:00–3:00 PM</b> at the
      first, <b>3:00–6:00 PM</b> at the second &mdash; paired only when they're within
      <b>{ctx['max_pair_min']} min</b> of each other, so the truck can swing between trade areas at
      3pm. {oneoff_note} Days run Friday + Saturday across {ctx['n_weekends']} weekend(s). The only
      drive shown is the {'live' if ctx['osrm_ok'] else 'straight-line'} hop between the day's two
      stores; confirm in Google Maps before locking the calendar.</p>
    {''.join(day_cards)}
    <p class="note">Model: 2 stores per field day (12–3 &amp; 3–6), Friday + Saturday only &mdash;
      4 stores per weekend. {ctx['total_stores']} stores &rarr; {ctx['total_days']} field days across
      {ctx['n_weekends']} weekends. Run as many or as few weekends as you like. Add ~30 min per stop
      for setup/teardown; where the store count is odd the final store runs solo (one session).</p>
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
    var d = m.days[0];
    var when = d ? ('Field Day '+d+' &middot; Wknd '+(Math.floor((d-1)/2)+1)+' '+((d%2===1)?'Fri':'Sat')) : '';
    var code = m.code ? '<br><span style="color:#888">'+m.code+'</span>' : '';
    L.marker([m.lat,m.lng],{{icon:icon}}).addTo(map)
      .bindPopup('<b>'+m.name+'</b><br>'+m.addr+'<br><b>'+when+'</b> &middot; '+m.group+code);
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
