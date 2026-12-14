import argparse
import csv
import json
import math
import os
import shutil
import time
import urllib.parse
import urllib.request
from collections import defaultdict

DATA_DIR = "Modena_openOMSI"
MAP_NAME = "Modena"
MAP_OUT_DIR = os.path.join(DATA_DIR, "maps", MAP_NAME)
OSM_CACHE = os.path.join(DATA_DIR, "osm_fase1_cache.json")

TILE_SIZE = 300.0
MAX_SEG_LEN = 60.0
ROAD_Z_OFFSET = 0.02
MAX_SNAP_DIST = 45.0  # Distanza massima (m) per agganciare fermate/entrypoint alla strada
FASE1_LINES = {"MO7", "MO11", "MO7F"}

DEFAULT_SPLINE_WIDE = r"Splines\Marcel\str_2spur_11m_Seeburger1.sli"
DEFAULT_SPLINE_STD = r"Splines\Marcel\str_2spur_8m_altonaer1.sli"

ENTRYPOINT_STOPS = {
    "MO6910": "Sant'Anna Capolinea (11)",
    "MO6618": "Zodiaco Capolinea (11)",
    "MO149":  "Gottardi Capolinea (7)",
    "MO6909": "Gramsci Capolinea (7)",
    "MO6132": "Stazione FS (7)",
    "MO6119": "Stazione FS (11)",
    "MO5003": "Modena Autostazione",
}


def wgs84_to_utm32n(lat_deg, lon_deg):
    a = 6378137.0
    f = 1.0 / 298.257223563
    e2 = 2 * f - f * f
    ep2 = e2 / (1.0 - e2)
    k0 = 0.9996
    lon0 = math.radians(9.0)

    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)

    N = a / math.sqrt(1.0 - e2 * math.sin(lat) ** 2)
    T = math.tan(lat) ** 2
    C = ep2 * math.cos(lat) ** 2
    A = math.cos(lat) * (lon - lon0)

    M = a * (
        (1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256) * lat
        - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * math.sin(2 * lat)
        + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * math.sin(4 * lat)
        - (35 * e2**3 / 3072) * math.sin(6 * lat)
    )

    easting = 500000.0 + k0 * N * (
        A
        + (1 - T + C) * A**3 / 6.0
        + (5 - 18 * T + T**2 + 72 * C - 58 * ep2) * A**5 / 120.0
    )
    northing = k0 * (
        M
        + N
        * math.tan(lat)
        * (
            A**2 / 2.0
            + (5 - T + 9 * C + 4 * C**2) * A**4 / 24.0
            + (61 - 58 * T + T**2 + 600 * C - 330 * ep2) * A**6 / 720.0
        )
    )
    return easting, northing


def write_utf16_crlf(path, lines):
    text = "\r\n".join(lines) + "\r\n"
    with open(path, "wb") as f:
        f.write(text.encode("utf-16"))


def read_map_text(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig", errors="replace")


def find_file_ci(base_dir, rel_parts):
    cur = base_dir
    matched = []
    for part in rel_parts:
        if not os.path.isdir(cur):
            return None, None
        target = part.lower()
        found = next((e for e in os.listdir(cur) if e.lower() == target), None)
        if found is None:
            return None, None
        cur = os.path.join(cur, found)
        matched.append(found)
    return cur, "\\".join(matched)


def detect_spline_template(omsi_dir):
    cfg = {
        "prefix_lines": ["0"],
        "extra_after_rad": 4,
        "coord_order": "XZY",
        "spline_wide": DEFAULT_SPLINE_WIDE,
        "spline_std": DEFAULT_SPLINE_STD,
    }
    if not omsi_dir:
        return cfg

    sample_tile, _ = find_file_ci(omsi_dir, ["maps", "Grundorf", "tile_0_0.map"])
    if sample_tile and os.path.exists(sample_tile):
        lines = [ln.strip() for ln in read_map_text(sample_tile).splitlines()]
        blocks = []
        for i, ln in enumerate(lines):
            if ln == "[spline]":
                block = []
                for j in range(i + 1, min(i + 30, len(lines))):
                    if not lines[j] or lines[j].startswith("[") or lines[j].startswith("Spline Nr."):
                        break
                    block.append(lines[j])
                if block:
                    blocks.append(block)

        if blocks:
            first = blocks[0]
            sli_idx = next((idx for idx, val in enumerate(first) if val.lower().endswith(".sli")), -1)
            if sli_idx >= 0:
                cfg["prefix_lines"] = first[:sli_idx]
                rad_idx = sli_idx + 9
                cfg["extra_after_rad"] = max(0, len(first) - (rad_idx + 1))

                c1_vals, c2_vals = [], []
                for b in blocks:
                    if len(b) > sli_idx + 6:
                        try:
                            c1_vals.append(float(b[sli_idx + 5]))
                            c2_vals.append(float(b[sli_idx + 6]))
                        except ValueError:
                            pass
                if c1_vals and c2_vals:
                    cfg["coord_order"] = (
                        "XZY"
                        if (max(c1_vals) - min(c1_vals)) < (max(c2_vals) - min(c2_vals))
                        else "XYZ"
                    )

                g_parts = [p for p in first[sli_idx].replace("/", "\\").split("\\") if p]
                _, real_g_sli = find_file_ci(omsi_dir, g_parts)
                if real_g_sli:
                    cfg["spline_wide"] = real_g_sli
                    cfg["spline_std"] = real_g_sli

    for key, default_rel in [("spline_wide", DEFAULT_SPLINE_WIDE), ("spline_std", DEFAULT_SPLINE_STD)]:
        parts = [p for p in default_rel.split("\\") if p]
        _, real_rel = find_file_ci(omsi_dir, parts)
        if real_rel:
            cfg[key] = real_rel

    return cfg


def fetch_osm_roads(min_lat, min_lon, max_lat, max_lon, force_download=False):
    if os.path.exists(OSM_CACHE) and not force_download:
        print(f"Carico strade OSM dalla cache locale: {OSM_CACHE}")
        with open(OSM_CACHE, "r", encoding="utf-8") as f:
            return json.load(f)

    query = f"""
    [out:json][timeout:60];
    way["highway"~"^(primary|primary_link|secondary|secondary_link|tertiary|tertiary_link|residential|unclassified|living_street|bus_guideway|busway)$"]({min_lat:.6f},{min_lon:.6f},{max_lat:.6f},{max_lon:.6f});
    out body;
    >;
    out skel qt;
    """.strip()

    endpoints = [
        "https://overpass.private.coffee/api/interpreter",
        "https://overpass-api.de/api/interpreter",
    ]
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_err = None
    for attempt in range(2):
        for url in endpoints:
            try:
                req = urllib.request.Request(
                    url,
                    data=data,
                    headers={"User-Agent": "ModenaOpenOMSI-Builder/1.3", "Accept": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=75) as resp:
                    raw = resp.read().decode("utf-8", errors="replace").strip()
                if not raw.startswith("{"):
                    raise ValueError(f"Risposta non JSON ({raw[:100]!r})")
                payload = json.loads(raw)
                with open(OSM_CACHE, "w", encoding="utf-8") as f:
                    json.dump(payload, f)
                return payload
            except Exception as exc:
                last_err = exc
        if attempt == 0:
            time.sleep(10)
    raise RuntimeError(f"Impossibile scaricare i dati da Overpass API: {last_err}")


def subdivide_segment(x1, y1, x2, y2, max_len=MAX_SEG_LEN):
    dist = math.hypot(x2 - x1, y2 - y1)
    if dist < 1.5:
        return []
    steps = max(1, int(math.ceil(dist / max_len)))
    pts = []
    for k in range(steps):
        t0 = k / steps
        t1 = (k + 1) / steps
        pts.append((
            x1 + (x2 - x1) * t0,
            y1 + (y2 - y1) * t0,
            x1 + (x2 - x1) * t1,
            y1 + (y2 - y1) * t1,
        ))
    return pts


def compute_stop_travel_vectors(patterns, stops_by_id):
    """Ricava per ogni fermata il vettore medio di marcia lungo i percorsi GTFS."""
    vecs = defaultdict(list)
    for pat in patterns:
        if pat["line"] not in FASE1_LINES:
            continue
        seq = pat["stops"]
        for i, st in enumerate(seq):
            sid = st["stop_id"]
            if sid not in stops_by_id:
                continue
            p_cur = stops_by_id[sid]
            dx, dy = 0.0, 0.0
            if i + 1 < len(seq) and seq[i + 1]["stop_id"] in stops_by_id:
                p_nxt = stops_by_id[seq[i + 1]["stop_id"]]
                dx += p_nxt["x_m"] - p_cur["x_m"]
                dy += p_nxt["y_m"] - p_cur["y_m"]
            if i > 0 and seq[i - 1]["stop_id"] in stops_by_id:
                p_prv = stops_by_id[seq[i - 1]["stop_id"]]
                dx += p_cur["x_m"] - p_prv["x_m"]
                dy += p_cur["y_m"] - p_prv["y_m"]
            norm = math.hypot(dx, dy)
            if norm > 1.0:
                vecs[sid].append((dx / norm, dy / norm))

    avg_vec = {}
    for sid, items in vecs.items():
        sx = sum(v[0] for v in items)
        sy = sum(v[1] for v in items)
        norm = math.hypot(sx, sy)
        if norm > 1e-4:
            avg_vec[sid] = (sx / norm, sy / norm)
    return avg_vec


def snap_to_road(px, py, hint_vec, seg_grid, is_entrypoint=False):
    """
    Aggancia (px, py) al segmento stradale OSM più vicino.
    - is_entrypoint=True : posiziona al centro della corsia destra (+1.8m / +2.4m) con rotazione di marcia.
    - is_entrypoint=False: posiziona sul bordo marciapiede destro (+4.3m / +5.8m) per bus_stop.sco.
    """
    gx = int(math.floor(px / 100.0))
    gy = int(math.floor(py / 100.0))

    best = None
    best_dist = MAX_SNAP_DIST

    for dx_g in (-1, 0, 1):
        for dy_g in (-1, 0, 1):
            for seg in seg_grid.get((gx + dx_g, gy + dy_g), ()):
                x1, y1, x2, y2, is_wide, oneway = seg
                sdx = x2 - x1
                sdy = y2 - y1
                len2 = sdx * sdx + sdy * sdy
                if len2 < 1e-4:
                    continue
                t = ((px - x1) * sdx + (py - y1) * sdy) / len2
                t = max(0.0, min(1.0, t))
                cx = x1 + t * sdx
                cy = y1 + t * sdy
                d = math.hypot(px - cx, py - cy)
                if d < best_dist:
                    best_dist = d
                    best = (cx, cy, sdx, sdy, is_wide, oneway)

    if best is None:
        rot = math.degrees(math.atan2(hint_vec[0], hint_vec[1])) % 360.0 if hint_vec else 0.0
        return px, py, rot, False

    cx, cy, sdx, sdy, is_wide, oneway = best
    slen = math.hypot(sdx, sdy)
    ux, uy = sdx / slen, sdy / slen

    # Rispetta senso unico OSM; su doppio senso allinea al verso di percorrenza del bus
    if oneway == "-1":
        ux, uy = -ux, -uy
    elif oneway != "yes" and hint_vec is not None:
        if (ux * hint_vec[0] + uy * hint_vec[1]) < 0.0:
            ux, uy = -ux, -uy

    rot = math.degrees(math.atan2(ux, uy)) % 360.0
    # Normale destra rispetto al senso di marcia (ux, uy)
    rx, ry = uy, -ux

    if is_entrypoint:
        # Al centro della corsia destra (o centro carreggiata su senso unico stretto)
        if oneway in ("yes", "-1") and not is_wide:
            offset_r = 0.0
        else:
            offset_r = 2.4 if is_wide else 1.8
    else:
        # Sul bordo esterno destro (marciapiede) per il cubo fermata
        offset_r = 5.8 if is_wide else 4.3

    nx = round(cx + rx * offset_r, 3)
    ny = round(cy + ry * offset_r, 3)
    return nx, ny, round(rot, 3), True


def main():
    parser = argparse.ArgumentParser(description="Rifinitura strade OSM, fermate ed entrypoint openOMSI Fase 1.")
    parser.add_argument("--omsi", default="", help="Percorso cartella installazione OMSI 2")
    parser.add_argument("--traffic", type=float, default=3.5, help="Densità traffico stradale (default: 3.5)")
    parser.add_argument("--pedestrians", type=float, default=3.0, help="Densità pedoni (default: 3.0)")
    parser.add_argument("--refresh-osm", action="store_true", help="Forza nuovo download OSM")
    args = parser.parse_args()

    stops_csv = os.path.join(DATA_DIR, "fermate_coordinate_utm.csv")
    patterns_json = os.path.join(DATA_DIR, "sequenze_percorsi.json")
    if not os.path.exists(stops_csv) or not os.path.exists(patterns_json):
        raise FileNotFoundError("Esegui prima 'prepara_mappa_openomsi.py'.")

    cfg = detect_spline_template(args.omsi)
    os.makedirs(MAP_OUT_DIR, exist_ok=True)
    os.makedirs(os.path.join(MAP_OUT_DIR, "TTData"), exist_ok=True)
    os.makedirs(os.path.join(MAP_OUT_DIR, "openomsi-realmap"), exist_ok=True)

    # 1. Carica fermate proiettate
    stops_by_id = {}
    origin_samples = []
    with open(stops_csv, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            sid = row["stop_id"].strip()
            lat, lon = float(row["lat"]), float(row["lon"])
            xm, ym = float(row["x_m"]), float(row["y_m"])
            stops_by_id[sid] = {
                "stop_id": sid,
                "stop_name": row["stop_name"].strip(),
                "lat": lat,
                "lon": lon,
                "x_m": xm,
                "y_m": ym,
                "tile_x": int(row["tile_x"]),
                "tile_y": int(row["tile_y"]),
            }
            if "STAZIONE FS" in row["stop_name"].upper():
                e, n = wgs84_to_utm32n(lat, lon)
                origin_samples.append((e - xm, n - ym))

    origin_x = sum(p[0] for p in origin_samples) / len(origin_samples)
    origin_y = sum(p[1] for p in origin_samples) / len(origin_samples)

    with open(patterns_json, "r", encoding="utf-8") as f:
        patterns = json.load(f)

    travel_vecs = compute_stop_travel_vectors(patterns, stops_by_id)

    fase1_stop_ids = set()
    for pat in patterns:
        if pat["line"] in FASE1_LINES:
            for st in pat["stops"]:
                fase1_stop_ids.add(st["stop_id"])

    tiles = set()
    lats, lons = [], []
    for sid in fase1_stop_ids:
        info = stops_by_id[sid]
        lats.append(info["lat"])
        lons.append(info["lon"])
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                tiles.add((info["tile_x"] + dx, info["tile_y"] + dy))

    sa_stop = stops_by_id["MO6910"]
    dep_raw_x = sa_stop["x_m"] + 240.0
    dep_raw_y = sa_stop["y_m"] - 45.0
    dep_tx0 = math.floor(dep_raw_x / TILE_SIZE)
    dep_ty0 = math.floor(dep_raw_y / TILE_SIZE)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            tiles.add((dep_tx0 + dx, dep_ty0 + dy))

    # 2. Carica strade OSM e costruisci griglia spaziale per lo snap
    pad_deg = 0.004
    osm_data = fetch_osm_roads(
        min(lats) - pad_deg,
        min(lons) - pad_deg,
        max(lats) + pad_deg,
        max(lons) + pad_deg,
        force_download=args.refresh_osm,
    )

    nodes_xy = {}
    ways = []
    for el in osm_data.get("elements", []):
        if el["type"] == "node":
            e, n = wgs84_to_utm32n(el["lat"], el["lon"])
            nodes_xy[el["id"]] = (e - origin_x, n - origin_y)
        elif el["type"] == "way" and "nodes" in el:
            ways.append(el)

    splines_by_tile = defaultdict(list)
    seg_grid = defaultdict(list)
    next_id = 1000
    total_splines = 0

    for w in ways:
        tags = w.get("tags", {})
        hw = tags.get("highway", "")
        if hw == "service" and tags.get("service") in ("driveway", "parking_aisle"):
            continue

        is_wide = hw in ("primary", "primary_link", "secondary", "secondary_link")
        oneway = tags.get("oneway", "no")
        sli_path = cfg["spline_wide"] if is_wide else cfg["spline_std"]

        nds = w["nodes"]
        raw_segs = []
        for a_id, b_id in zip(nds[:-1], nds[1:]):
            if a_id not in nodes_xy or b_id not in nodes_xy:
                continue
            x1, y1 = nodes_xy[a_id]
            x2, y2 = nodes_xy[b_id]
            raw_segs.extend(subdivide_segment(x1, y1, x2, y2))

        if not raw_segs:
            continue

        way_entries = []
        for x1, y1, x2, y2 in raw_segs:
            tx = math.floor(x1 / TILE_SIZE)
            ty = math.floor(y1 / TILE_SIZE)
            if (tx, ty) not in tiles:
                continue
            dx = x2 - x1
            dy = y2 - y1
            length = math.hypot(dx, dy)
            if length < 1.0:
                continue

            # Indicizza segmento nella griglia 100x100m per lo snap
            mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
            seg_grid[(int(math.floor(mx / 100.0)), int(math.floor(my / 100.0)))].append(
                (x1, y1, x2, y2, is_wide, oneway)
            )

            rot = math.degrees(math.atan2(dx, dy)) % 360.0
            entry = {
                "tile": (tx, ty),
                "sli": sli_path,
                "id": next_id,
                "prev_id": 0,
                "next_id": 0,
                "lx": round(x1 - tx * TILE_SIZE, 3),
                "ly": round(y1 - ty * TILE_SIZE, 3),
                "z": ROAD_Z_OFFSET,
                "rot": round(rot, 3),
                "length": round(length, 3),
                "radius": 0.0,
            }
            next_id += 1
            way_entries.append(entry)

        for idx in range(len(way_entries)):
            if idx > 0:
                way_entries[idx]["prev_id"] = way_entries[idx - 1]["id"]
            if idx < len(way_entries) - 1:
                way_entries[idx]["next_id"] = way_entries[idx + 1]["id"]
            splines_by_tile[way_entries[idx]["tile"]].append(way_entries[idx])
            total_splines += 1

    # 3. Posiziona e allinea Entrypoint e Fermate sulle strade
    objects_by_tile = defaultdict(list)

    def add_object(global_x, global_y, sco, rot, strings):
        nonlocal next_id
        tx = math.floor(global_x / TILE_SIZE)
        ty = math.floor(global_y / TILE_SIZE)
        tiles.add((tx, ty))
        lx = min(max(global_x - tx * TILE_SIZE, 0.05), TILE_SIZE - 0.05)
        ly = min(max(global_y - ty * TILE_SIZE, 0.05), TILE_SIZE - 0.05)
        objects_by_tile[(tx, ty)].append({
            "sco": sco,
            "id": next_id,
            "lx": round(lx, 3),
            "ly": round(ly, 3),
            "z": 0.05,
            "rot": round(rot, 3),
            "strings": strings,
        })
        next_id += 1

    # Deposito SETA (verso Sant'Anna Capolinea / Centro)
    dep_hint = travel_vecs.get("MO6910")
    dep_x, dep_y, dep_rot, dep_snapped = snap_to_road(
        dep_raw_x, dep_raw_y, dep_hint, seg_grid, is_entrypoint=True
    )
    add_object(
        dep_x,
        dep_y,
        r"Sceneryobjects\Generic\entrypoint_bus.sco",
        dep_rot,
        ["Deposito SETA Sant'Anna"],
    )

    snapped_stops = 0
    snapped_eps = 0

    for sid in sorted(fase1_stop_ids):
        info = stops_by_id[sid]
        hint = travel_vecs.get(sid)

        sx, sy, srot, ok_s = snap_to_road(
            info["x_m"], info["y_m"], hint, seg_grid, is_entrypoint=False
        )
        if ok_s:
            snapped_stops += 1
        add_object(
            sx,
            sy,
            r"Sceneryobjects\Generic\bus_stop.sco",
            srot,
            [sid, "20", "0", "20", "5", "0", "0"],
        )

        if sid in ENTRYPOINT_STOPS:
            ex, ey, erot, ok_e = snap_to_road(
                info["x_m"], info["y_m"], hint, seg_grid, is_entrypoint=True
            )
            if ok_e:
                snapped_eps += 1
            # Arretra di 6 metri lungo la corsia rispetto alla palina fermata
            rad = math.radians(erot)
            ex -= math.sin(rad) * 6.0
            ey -= math.cos(rad) * 6.0
            add_object(
                ex,
                ey,
                r"Sceneryobjects\Generic\entrypoint_bus.sco",
                erot,
                [ENTRYPOINT_STOPS[sid]],
            )

    # 4. Scrivi tile_X_Y.map (UTF-16LE)
    sorted_tiles = sorted(tiles)
    for tx, ty in sorted_tiles:
        tile_lines = [
            "This file was created for openOMSI (Modena SETA)",
            "",
            "[version]",
            "14",
            "",
            "[terrain]",
            "",
            "///////////////////////////",
            "    Splines",
            "///////////////////////////",
            "",
        ]

        for s_idx, sp in enumerate(splines_by_tile.get((tx, ty), [])):
            if cfg["coord_order"] == "XZY":
                c0, c1, c2 = sp["lx"], sp["z"], sp["ly"]
            else:
                c0, c1, c2 = sp["lx"], sp["ly"], sp["z"]

            tile_lines.extend([
                f"Spline Nr. {s_idx}",
                "[spline]",
                *cfg["prefix_lines"],
                sp["sli"],
                str(sp["id"]),
                str(sp["prev_id"]),
                str(sp["next_id"]),
                f"{c0:.3f}",
                f"{c1:.3f}",
                f"{c2:.3f}",
                f"{sp['rot']:.3f}",
                f"{sp['length']:.3f}",
                f"{sp['radius']:.3f}",
                *["0"] * cfg["extra_after_rad"],
                "",
            ])

        tile_lines.extend([
            "///////////////////////////",
            "    Objects",
            "///////////////////////////",
            "",
        ])

        for o_idx, obj in enumerate(objects_by_tile.get((tx, ty), [])):
            tile_lines.extend([
                f"Object Nr. {o_idx}",
                "[object]",
                "0",
                obj["sco"],
                str(obj["id"]),
                f"{obj['lx']:.3f}",
                f"{obj['ly']:.3f}",
                f"{obj['z']:.3f}",
                f"{obj['rot']:.3f}",
                "0",
                "0",
                str(len(obj["strings"])),
                *obj["strings"],
                "",
            ])

        write_utf16_crlf(os.path.join(MAP_OUT_DIR, f"tile_{tx}_{ty}.map"), tile_lines)

    # 5. Scrivi global.cfg con traffico bilanciato
    global_lines = [
        "This file was created for openOMSI (Modena SETA)",
        "",
        "[name]",
        MAP_NAME,
        "",
        "[friendlyname]",
        "Modena (SETA) - Fase 1",
        "",
        "[description]",
        "Rete urbana di Modena (SETA) per openOMSI.",
        "Fase 1: Deposito Sant'Anna, Linee MO11, MO7 e MO7F con rete stradale OSM.",
        "[end]",
        "",
        "[version]",
        "14",
        "",
        "[NextIDCode]",
        str(next_id + 50),
        "",
        "[backgroundimage]",
        "0",
        "",
        "0",
        "0",
        "0",
        "0",
        "",
        "[groundtex]",
        r"texture\gras.bmp",
        r"texture\gras_det.bmp",
        "0",
        "1",
        "60",
        "",
        "[groundtex]",
        r"texture\str_asphdrk.bmp",
        r"texture\gras_det.bmp",
        "0",
        "1",
        "30",
        "",
        "[trafficdensity_road]",
        f"{args.traffic:.3f}",
        "0.600",
        "",
        "[trafficdensity_passenger]",
        f"{args.pedestrians:.3f}",
        "0.500",
        "",
        "[moneysystem]",
        r"Money\DM\DM.cfg",
        "",
        "[ticketpack]",
        r"TicketPacks\Berlin_1\Berlin_1.otp",
        "",
        "[years]",
        "2024",
        "2026",
        "",
        "[realyear]",
        "",
    ]
    for tx, ty in sorted_tiles:
        global_lines.extend(["[map]", str(tx), str(ty), f"tile_{tx}_{ty}.map", ""])

    write_utf16_crlf(os.path.join(MAP_OUT_DIR, "global.cfg"), global_lines)

    hof_src = os.path.join(DATA_DIR, "Modena.hof")
    if os.path.exists(hof_src):
        shutil.copy2(hof_src, os.path.join(MAP_OUT_DIR, "Modena.hof"))

    print(f"Rifinitura completata in: {os.path.abspath(MAP_OUT_DIR)}")
    print(f" - Fermate allineate alle strade : {snapped_stops}/{len(fase1_stop_ids)}")
    print(f" - Entrypoint centrati in corsia : {snapped_eps + (1 if dep_snapped else 0)}/{len(ENTRYPOINT_STOPS) + 1}")
    print(f" - Traffico / Pedoni             : {args.traffic} / {args.pedestrians}")


if __name__ == "__main__":
    main()