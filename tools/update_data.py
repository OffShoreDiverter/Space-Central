#!/usr/bin/env python3
"""Refresh data/hub.json for the Space Central hub.

Runs hourly from GitHub Actions. Sources (all free, no keys):
  - Launch Library 2 (thespacedevs.com): rocket stats, launches, crew, stations.
    Free tier allows 15 requests an hour, so each run refreshes only the
    stalest items, up to LL2_BUDGET requests.
  - JPL Horizons: positions and speeds of planets and deep-space probes.
  - CelesTrak: satellite orbits (ISS, Tiangong, famous satellites) and
    constellation counts. Refreshed at most every 6 hours, as CelesTrak asks.
  - Spaceflight News API: the latest headline for each deep-space probe,
    every 6 hours.

Every item keeps its last good value if a fetch fails.
"""
import json, math, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "hub.json")
CURATED = os.path.join(ROOT, "data", "curated.json")
LL2 = "https://ll.thespacedevs.com/2.3.0"
LL2_BUDGET = int(os.environ.get("LL2_BUDGET", "12"))
UA = {"User-Agent": "space-central-hub/1.0 (GitHub Actions)"}
NOW = datetime.now(timezone.utc)

ROCKETS = json.load(open(CURATED))["rockets"]


def get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def getj(url):
    return json.loads(get(url))


def age_h(meta, key):
    t = meta.get(key)
    if not t:
        return 1e9
    return (NOW - datetime.fromisoformat(t)).total_seconds() / 3600


def img(o):
    i = (o or {}).get("image")
    if isinstance(i, dict):
        return i.get("thumbnail_url") or i.get("image_url")
    return i if isinstance(i, str) else None


def matches(rk, cfg):
    name = (cfg or {}).get("full_name") or (cfg or {}).get("name") or ""
    if not re.search(rk["match"], name, re.I):
        return False
    return not (rk.get("exclude") and re.search(rk["exclude"], name, re.I))


def slim_launch(l):
    cfg = ((l.get("rocket") or {}).get("configuration")) or {}
    pad = l.get("pad") or {}
    st = l.get("status") or {}
    m = l.get("mission") or {}
    return {
        "name": l.get("name"),
        "net": l.get("net"),
        "status": st.get("abbrev") or st.get("name"),
        "status_id": st.get("id"),
        "rocket": cfg.get("full_name") or cfg.get("name"),
        "provider": (l.get("launch_service_provider") or {}).get("name"),
        "mission": m.get("name"),
        "desc": m.get("description"),
        "type": m.get("type"),
        "orbit": (m.get("orbit") or {}).get("abbrev"),
        "pad": pad.get("name"),
        "location": (pad.get("location") or {}).get("name"),
        "country": (pad.get("country") or {}).get("alpha_2_code") if isinstance(pad.get("country"), dict) else None,
        "url": "https://www.nextspaceflight.com/launches/?search=" + urllib.parse.quote(l.get("name") or ""),
        "slug": l.get("slug"),
        "video": video(l),
        "live": bool(l.get("webcast_live")),
    }


def video(l):
    """First webcast link, if Launch Library lists one (https only)."""
    vids = l.get("vid_urls") or l.get("vidURLs") or []
    vids = sorted((v for v in vids if isinstance(v, dict)), key=lambda v: v.get("priority") or 99)
    for v in vids:
        u = v.get("url") or ""
        if u.startswith("https://"):
            return u
    return None


# ---------- Launch Library 2 tasks ----------

def t_stations(hub):
    d = getj(f"{LL2}/space_stations/?status=1&mode=detailed&limit=10")
    out = []
    for s in d.get("results", []):
        crew = []
        for ex in s.get("active_expeditions") or []:
            for c in ex.get("crew") or []:
                a = c.get("astronaut") or {}
                crew.append({
                    "id": a.get("id"), "name": a.get("name"),
                    "agency": (a.get("agency") or {}).get("abbrev"),
                    "role": (c.get("role") or {}).get("role"),
                    "img": img(a), "expedition": ex.get("name"),
                })
        docked = []
        for dl in s.get("docking_location") or []:
            cur = dl.get("currently_docked") or dl.get("docked")
            if not cur:
                continue
            fv = cur.get("flight_vehicle_target") or cur.get("flight_vehicle") or cur.get("flight_vehicle_chaser") or {}
            sc = (fv.get("spacecraft") or {}) if isinstance(fv, dict) else {}
            pf = cur.get("payload_flight_target") or cur.get("payload_flight_chaser") or cur.get("payload_flight") or {}
            name = sc.get("name") or ((pf.get("payload") or {}).get("name") if isinstance(pf, dict) else None)
            launch = (fv.get("launch") if isinstance(fv, dict) else None) or (pf.get("launch") if isinstance(pf, dict) else None) or {}
            docked.append({
                "port": dl.get("name"), "name": name,
                "config": ((sc.get("spacecraft_config") or {}).get("name")),
                "mission": launch.get("name"), "docked": cur.get("docking"),
            })
        out.append({"id": s.get("id"), "name": s.get("name"), "crew": crew,
                    "onboard": s.get("onboard_crew"), "docked": docked,
                    "owners": [o.get("abbrev") for o in s.get("owners") or []]})
    hub["stations"] = out


def t_astronauts(hub):
    d = getj(f"{LL2}/astronauts/?in_space=true&limit=50&mode=detailed")
    hub["in_space"] = [{
        "id": a.get("id"), "name": a.get("name"),
        "agency": (a.get("agency") or {}).get("abbrev"),
        "last_flight": a.get("last_flight"), "img": img(a),
        "nationality": [n.get("nationality_name") for n in a.get("nationality") or []] if isinstance(a.get("nationality"), list) else a.get("nationality"),
    } for a in d.get("results", [])]


def t_crewed(hub):
    d = getj(f"{LL2}/launches/upcoming/?is_crewed=true&limit=6&mode=normal")
    hub["crewed_next"] = [slim_launch(l) for l in d.get("results", [])]


def t_recent(hub):
    d = getj(f"{LL2}/launches/previous/?limit=60&mode=normal")
    hub["recent"] = [slim_launch(l) for l in d.get("results", [])]


def t_next_launches(hub):
    """The next launches worldwide, for the Coming up list."""
    d = getj(f"{LL2}/launches/upcoming/?limit=12&mode=normal")
    hub["next_launches"] = [slim_launch(l) for l in d.get("results", [])]


def t_starship(hub):
    d = getj(f"{LL2}/launches/previous/?search=Starship&limit=40&mode=normal")
    fl = []
    for l in d.get("results", []):
        cfg = (l.get("rocket") or {}).get("configuration") or {}
        rk = next(r for r in ROCKETS if r["id"] == "starship")
        if not matches(rk, cfg):
            continue
        s = slim_launch(l)
        m = re.search(r"Flight\s*(\d+)", (l.get("name") or "") + " " + ((l.get("mission") or {}).get("name") or ""), re.I)
        s["flight"] = int(m.group(1)) if m else None
        fl.append(s)
    hub["starship"] = fl


def mk_stats(rk):
    def f(hub):
        q = urllib.parse.quote(rk["search"])
        d = getj(f"{LL2}/launcher_configurations/?search={q}&limit=50&mode=detailed")
        tot = ok = bad = pend = cons = 0
        first = None
        photo = None
        names = []
        for c in d.get("results", []):
            if not matches(rk, c):
                continue
            names.append(c.get("full_name") or c.get("name"))
            tot += c.get("total_launch_count") or 0
            ok += c.get("successful_launches") or 0
            bad += c.get("failed_launches") or 0
            pend += c.get("pending_launches") or 0
            cons = max(cons, c.get("consecutive_successful_launches") or 0)
            mf = c.get("maiden_flight")
            if mf and (first is None or mf < first):
                first = mf
            photo = photo or img(c)
        prev = (hub.get("stats") or {}).get(rk["id"]) or {}
        hub.setdefault("stats", {})[rk["id"]] = {
            "total": tot, "success": ok, "failed": bad,
            "partial": max(0, tot - ok - bad), "pending": pend,
            "streak": cons, "first": first, "img": photo, "configs": names,
        }
        milestone(hub, rk, prev.get("total"), tot, first)
    return f


def mk_launch(rk, kind):
    def f(hub):
        q = urllib.parse.quote(rk["search"])
        d = getj(f"{LL2}/launches/{kind}/?search={q}&limit=15&mode=normal")
        hit = None
        for l in d.get("results", []):
            if matches(rk, (l.get("rocket") or {}).get("configuration")):
                hit = slim_launch(l)
                break
        hub.setdefault(kind, {})[rk["id"]] = hit
    return f


def milestone(hub, rk, old, new, first):
    """Add an automatic records-feed entry when a rocket crosses a round number."""
    recs = hub.setdefault("auto_records", [])
    if old is not None and new and new > old:
        step = 100 if new >= 100 else 25 if new >= 25 else 5
        for n in range((old // step + 1) * step, new + 1, step):
            recs.insert(0, {"kind": "ms", "title": f"{rk['name']} reaches {n} launches",
                            "text": f"{rk['company']}'s {rk['name']} has now flown {n} times.",
                            "rocket": rk["name"], "country": "USA", "date": NOW.date().isoformat()})
    if first and old is None:
        try:
            if NOW - datetime.fromisoformat(first).replace(tzinfo=timezone.utc) < timedelta(days=30):
                recs.insert(0, {"kind": "fs", "title": f"First flight of {rk['name']}",
                                "text": f"{rk['company']}'s new rocket made its first launch.",
                                "rocket": rk["name"], "country": "USA", "date": first})
        except ValueError:
            pass
    del recs[40:]


# ---------- JPL Horizons ----------

BODIES = {"mercury": "199", "venus": "299", "earth": "399", "mars": "499", "jupiter": "599",
          "saturn": "699", "uranus": "799", "neptune": "899", "moon": "301"}


def horizons(cmd):
    """Heliocentric position of one body. Returns (vector, target name), or a list of
    (id, name) matches when cmd is a name that fits more than one body."""
    day = NOW.strftime("%Y-%m-%d")
    nxt = (NOW + timedelta(days=1)).strftime("%Y-%m-%d")
    p = {"format": "json", "COMMAND": f"'{cmd}'", "OBJ_DATA": "NO", "MAKE_EPHEM": "YES",
         "EPHEM_TYPE": "VECTORS", "CENTER": "'500@10'", "START_TIME": f"'{day}'",
         "STOP_TIME": f"'{nxt}'", "STEP_SIZE": "'1 d'", "VEC_TABLE": "2",
         "REF_PLANE": "ECLIPTIC", "OUT_UNITS": "KM-S", "CSV_FORMAT": "YES"}
    d = getj("https://ssd.jpl.nasa.gov/api/horizons.api?" + urllib.parse.urlencode(p))
    txt = d.get("result", "")
    m = re.search(r"\$\$SOE\s*(.+?)\n", txt, re.S)
    if not m:
        rows = re.findall(r"^\s*(-?\d+)\s{2,}(\S.*?)\s*$", txt, re.M)
        if rows and "match" in txt.lower():
            return [(i, n) for i, n in rows]
        raise RuntimeError(f"Horizons {cmd}: no data: {txt[:200]}")
    f = [x.strip() for x in m.group(1).split(",")]
    x, y, z, vx, vy, vz = map(float, f[2:8])
    t = re.search(r"Target body name:\s*(.+?)\s*(\{|$)", txt, re.M)
    return {"x": x, "y": y, "z": z, "v": (vx * vx + vy * vy + vz * vz) ** 0.5}, (t.group(1) if t else "")


def hz_items(curated):
    """Every probe or observatory the map places with Horizons, as curated entries."""
    return [p for p in curated["probes"] + curated.get("probes_intl", []) + curated.get("probes_more", [])
            + curated.get("lpoint", []) if p.get("horizons") or p.get("hz_find")]


def hz_one(p, ids):
    """Position for one curated entry. Entries can name a Horizons ID, or a search word plus
    the name the result must carry, so a wrong or reused ID never places the wrong craft."""
    want = re.compile(p["hz_name"], re.I) if p.get("hz_name") else None
    cmd = ids.get(p["id"]) or p.get("horizons") or p["hz_find"]
    r = horizons(cmd)
    if isinstance(r, list):  # a name search that matched several bodies
        pick = [i for i, n in r if want and want.search(n)]
        if not pick:
            raise RuntimeError(f"no match for {cmd}")
        time.sleep(1)
        cmd = pick[0]
        r = horizons(cmd)
        if isinstance(r, list):
            raise RuntimeError(f"{cmd} still ambiguous")
    vec, name = r
    if want and not want.search(name):
        raise RuntimeError(f"{cmd} is {name!r}, not {p['hz_name']}")
    ids[p["id"]] = str(cmd)
    return vec


def t_horizons(hub, curated):
    pos = dict(hub.get("positions") or {})
    ids = dict(hub.get("_hz_ids") or {})
    errs, failed = [], []
    for k, c in BODIES.items():
        try:
            pos[k] = horizons(c)[0]
        except Exception as e:  # keep last value
            errs.append(f"{k}: {e}")
        time.sleep(1)
    for p in hz_items(curated):
        try:
            v = hz_one(p, ids)
            E = pos.get("earth")
            if p.get("lpoint") and E and math.dist((v["x"], v["y"], v["z"]), (E["x"], E["y"], E["z"])) > 3e6:
                raise RuntimeError("not near Earth, so not at a Lagrange point")
            pos[p["id"]] = v
        except Exception as e:  # keep last value
            ids.pop(p["id"], None)
            failed.append(p["id"])
            errs.append(f"{p['id']}: {str(e)[:120]}")
        time.sleep(1)
    hub["positions"] = pos
    hub["positions_at"] = NOW.isoformat()
    hub["_hz_ids"] = ids
    hub["_hz_failed"] = failed
    if errs:
        raise RuntimeError("; ".join(errs))


# ---------- CelesTrak ----------

CT = "https://celestrak.org/NORAD/elements/gp.php"


def omm(sat):
    keep = ["OBJECT_NAME", "OBJECT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION",
            "RA_OF_ASC_NODE", "ARG_OF_PERICENTER", "MEAN_ANOMALY", "EPHEMERIS_TYPE",
            "CLASSIFICATION_TYPE", "NORAD_CAT_ID", "ELEMENT_SET_NO", "REV_AT_EPOCH",
            "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT"]
    return {k: sat.get(k) for k in keep}


def t_celestrak(hub, curated):
    errs = []
    st = getj(f"{CT}?GROUP=stations&FORMAT=json")
    want = {25544: "ISS", 48274: "Tiangong"}
    hub["station_orbits"] = {want[s["NORAD_CAT_ID"]]: omm(s) for s in st if s.get("NORAD_CAT_ID") in want}
    time.sleep(2)
    fam = dict(hub.get("famous") or {})
    for f in curated["famous"]:
        try:
            if f.get("group"):
                g = getj(f"{CT}?GROUP={f['group']}&FORMAT=json")
                fam[f["id"]] = {"count": len(g), "omm": omm(g[0]) if g else None}
            else:
                g = getj(f"{CT}?CATNR={f['norad']}&FORMAT=json")
                fam[f["id"]] = {"omm": omm(g[0]) if g else None}
        except Exception as e:
            errs.append(f"{f['id']}: {e}")
        time.sleep(2)
    hub["famous"] = fam
    con = dict(hub.get("constellations") or {})
    yr = str(NOW.year) + "-"
    for c in curated["constellations"]:
        g = None
        for grp in c["groups"]:
            try:
                g = getj(f"{CT}?GROUP={grp}&FORMAT=json")
                if g:
                    break
            except Exception as e:
                errs.append(f"{c['id']}/{grp}: {e}")
            time.sleep(2)
        if g:
            con[c["id"]] = {"in_orbit": len(g),
                            "this_year": sum(1 for s in g if (s.get("OBJECT_ID") or "").startswith(yr))}
        time.sleep(2)
    hub["constellations"] = con
    if errs:
        raise RuntimeError("; ".join(errs))


def t_famous_new(hub, curated):
    """Fetch orbits for famous satellites just added to curated.json, without waiting 6 hours."""
    fam = dict(hub.get("famous") or {})
    errs = []
    for f in curated["famous"]:
        if f["id"] in fam or f.get("group"):
            continue
        try:
            g = getj(f"{CT}?CATNR={f['norad']}&FORMAT=json")
            fam[f["id"]] = {"omm": omm(g[0]) if g else None}
        except Exception as e:
            errs.append(f"{f['id']}: {e}")
        time.sleep(2)
    hub["famous"] = fam
    if errs:
        raise RuntimeError("; ".join(errs))


# ---------- Spaceflight News API ----------

SNAPI = "https://api.spaceflightnewsapi.net/v4/articles/"


def t_news(hub, curated):
    """Latest headline for each probe, matched on its name so a loose search can't pick the wrong story."""
    news = dict(hub.get("news") or {})
    errs = []
    for p in curated["probes"] + curated.get("probes_intl", []) + curated.get("probes_more", []):
        q, pat = p.get("news_q"), p.get("news_match")
        if not q:
            continue
        try:
            d = getj(SNAPI + "?" + urllib.parse.urlencode({"search": q, "limit": 10, "ordering": "-published_at"}))
            hit = None
            for a in d.get("results", []):
                text = (a.get("title") or "") + " " + (a.get("summary") or "")
                if (not pat or re.search(pat, text, re.I)) and (a.get("url") or "").startswith("https://"):
                    hit = {"title": a.get("title"), "url": a.get("url"),
                           "site": a.get("news_site"), "date": a.get("published_at")}
                    break
            if hit:
                news[p["id"]] = hit
        except Exception as e:
            errs.append(f"{p['id']}: {e}")
        time.sleep(1)
    hub["news"] = news
    if errs:
        raise RuntimeError("; ".join(errs))


# ---------- runner ----------

def main():
    curated = json.load(open(CURATED))
    try:
        hub = json.load(open(OUT))
    except Exception:
        hub = {}
    meta = hub.setdefault("_fetched", {})
    errors = {}

    ll2 = [("next_launches", 1, t_next_launches),
           ("stations", 1, t_stations), ("astronauts", 3, t_astronauts),
           ("crewed", 3, t_crewed), ("recent", 3, t_recent), ("starship", 6, t_starship)]
    for rk in ROCKETS:
        ll2 += [(f"stats:{rk['id']}", 8, mk_stats(rk)),
                (f"last:{rk['id']}", 6, mk_launch(rk, "previous")),
                (f"next:{rk['id']}", 4, mk_launch(rk, "upcoming"))]
    due = sorted([t for t in ll2 if age_h(meta, t[0]) >= t[1]], key=lambda t: -age_h(meta, t[0]))
    used = 0
    for key, _, fn in due:
        if used >= LL2_BUDGET:
            break
        used += 1
        try:
            fn(hub)
            meta[key] = NOW.isoformat()
        except urllib.error.HTTPError as e:
            errors[key] = f"HTTP {e.code}"
            if e.code == 429:
                break
        except Exception as e:
            errors[key] = str(e)[:300]
        time.sleep(1)

    for key, hours, fn in [("horizons", 6, t_horizons), ("celestrak", 6, t_celestrak), ("news", 6, t_news)]:
        # a newly added probe gets placed on the next run, not 6 hours later; one that just failed waits
        missing = key == "horizons" and any(
            p["id"] not in (hub.get("positions") or {}) and p["id"] not in (hub.get("_hz_failed") or [])
            for p in hz_items(curated))
        if age_h(meta, key) >= hours or missing:
            try:
                fn(hub, curated)
                meta[key] = NOW.isoformat()
            except Exception as e:
                errors[key] = str(e)[:2000]
                meta[key] = NOW.isoformat()  # partial data kept; don't hammer the source

    if any(f["id"] not in (hub.get("famous") or {}) and not f.get("group") for f in curated["famous"]):
        try:
            t_famous_new(hub, curated)
        except Exception as e:
            errors["famous_new"] = str(e)[:600]

    hub["updated"] = NOW.isoformat()
    hub["_errors"] = errors
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(hub, f, separators=(",", ":"), sort_keys=True)
    print(f"LL2 requests: {used}, due: {len(due)}, errors: {json.dumps(errors, indent=1)}")


if __name__ == "__main__":
    main()
