import csv
import io
import json
import math
import os
import re
import zipfile
from collections import defaultdict

ZIP_INPUT = "gtfs_modena_filtrato.zip"
OUT_DIR = "Modena_openOMSI"
TILE_SIZE = 300.0

TARGET_ORDER = [
    "MO7", "MO11", "MO2", "MO13", "MO13F", "MO7F", "MO4",
    "MO1", "MO10", "MO12", "MO3", "MO5", "MO6", "MO8", "MO9"
]
TARGET_SET = set(TARGET_ORDER)
FASE1_CORE = {"MO7", "MO11"}
FASE1_OPTIONAL = {"MO7F"}
FESTIVE_LINES = {"MO7F", "MO13F"}
HUB_KEYWORDS = ("STAZIONE", "AUTOSTAZIONE", "SANT'ANNA", "VIRGILIO", "DONNINO")


def wgs84_to_utm32n(lat_deg, lon_deg):
    """Proiezione Transverse Mercator WGS84 -> UTM Zone 32N (meridiano centrale 9E)."""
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


def time_to_sec(t_str):
    if not t_str:
        return 0
    parts = [int(p) for p in t_str.strip().split(":")]
    return parts[0] * 3600 + parts[1] * 60 + (parts[2] if len(parts) > 2 else 0)


def read_csv_zip(zf, name):
    with zf.open(name) as raw:
        return list(csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")))


def clean_label(name):
    return " ".join(name.strip().split())


def resolve_line_code(r):
    """Normalizza sempre sul codice MOx (es. MO7, MO11) indipendentemente da route_short_name."""
    rid = (r.get("route_id") or "").strip()
    short = (r.get("route_short_name") or "").strip()
    if rid in TARGET_SET:
        return rid
    if short in TARGET_SET:
        return short
    if short and f"MO{short}" in TARGET_SET:
        return f"MO{short}"
    return rid or short


def extract_line_number(line_code):
    m = re.search(r"\d+", line_code)
    return int(m.group()) if m else 99


def load_custom_routes(csv_path):
    """Carica eventuali codici percorso e testi display modificati dall'utente."""
    custom = {}
    if not os.path.exists(csv_path):
        return custom
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "variante_id" not in reader.fieldnames:
            return custom
        for row in reader:
            linea = row["linea"].strip()
            if linea in TARGET_SET:
                custom[(linea, row["variante_id"].strip())] = row
    return custom


def main():
    if not os.path.exists(ZIP_INPUT):
        raise FileNotFoundError(f"File '{ZIP_INPUT}' non trovato nella cartella corrente: {os.getcwd()}")

    os.makedirs(OUT_DIR, exist_ok=True)
    fase1_active = FASE1_CORE | FASE1_OPTIONAL

    with zipfile.ZipFile(ZIP_INPUT, "r") as zf:
        routes = read_csv_zip(zf, "routes.txt")
        trips = read_csv_zip(zf, "trips.txt")
        stops = read_csv_zip(zf, "stops.txt")
        stop_times = read_csv_zip(zf, "stop_times.txt")

    route_code = {r["route_id"].strip(): resolve_line_code(r) for r in routes}
    stops_by_id = {s["stop_id"]: s for s in stops}
    trips_by_id = {t["trip_id"]: t for t in trips}

    st_by_trip = defaultdict(list)
    for st in stop_times:
        if st["trip_id"] in trips_by_id:
            st_by_trip[st["trip_id"]].append(st)

    for tid in st_by_trip:
        st_by_trip[tid].sort(key=lambda r: int(r["stop_sequence"]))

    # 1. Raccogli corse valide e fermate effettivamente utilizzate
    valid_trips = {}
    used_stop_ids = set()
    for tid, t in trips_by_id.items():
        seq = st_by_trip.get(tid, [])
        if len(seq) < 2:
            continue
        valid_trips[tid] = t
        for r in seq:
            used_stop_ids.add(r["stop_id"])

    # 2. Proietta fermate in UTM 32N centrate su STAZIONE FS (0,0)
    raw_utm = {}
    stazione_coords = []
    for sid in used_stop_ids:
        s = stops_by_id[sid]
        e, n = wgs84_to_utm32n(float(s["stop_lat"]), float(s["stop_lon"]))
        raw_utm[sid] = (e, n)
        if "STAZIONE FS" in s["stop_name"].upper():
            stazione_coords.append((e, n))

    origin_x = sum(c[0] for c in stazione_coords) / len(stazione_coords)
    origin_y = sum(c[1] for c in stazione_coords) / len(stazione_coords)

    stops_info = {}
    for sid in sorted(used_stop_ids):
        s = stops_by_id[sid]
        e, n = raw_utm[sid]
        x = round(e - origin_x, 2)
        y = round(n - origin_y, 2)
        tx = math.floor(x / TILE_SIZE)
        ty = math.floor(y / TILE_SIZE)
        stops_info[sid] = {
            "stop_id": sid,
            "stop_name": clean_label(s["stop_name"]),
            "lat": s["stop_lat"],
            "lon": s["stop_lon"],
            "x_m": x,
            "y_m": y,
            "tile_x": tx,
            "tile_y": ty,
            "local_x": round(x - tx * TILE_SIZE, 2),
            "local_y": round(y - ty * TILE_SIZE, 2),
        }

    with open(os.path.join(OUT_DIR, "fermate_coordinate_utm.csv"), "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(next(iter(stops_info.values())).keys()))
        writer.writeheader()
        writer.writerows(stops_info.values())

    # 3. Aggrega varianti univoche per linea e calcola copertura tile
    tiles_all = set()
    tiles_fase1_core = set()
    tiles_fase1_with_7f = set()

    patterns = defaultdict(lambda: {"trips_count": 0, "departures": [], "deltas_sec": []})

    for tid, t in valid_trips.items():
        seq = st_by_trip[tid]
        code = route_code[t["route_id"].strip()]
        dir_id = t.get("direction_id", "0")
        stop_ids = tuple(r["stop_id"] for r in seq)

        for sid in stop_ids:
            tx, ty = stops_info[sid]["tile_x"], stops_info[sid]["tile_y"]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    tile = (tx + dx, ty + dy)
                    tiles_all.add(tile)
                    if code in FASE1_CORE:
                        tiles_fase1_core.add(tile)
                    if code in fase1_active:
                        tiles_fase1_with_7f.add(tile)

        pkey = (code, dir_id, stop_ids)
        p = patterns[pkey]
        p["trips_count"] += 1
        t0 = time_to_sec(seq[0].get("departure_time"))
        p["departures"].append(seq[0].get("departure_time", "")[:5])
        if not p["deltas_sec"]:
            p["deltas_sec"] = [max(0, time_to_sec(r.get("arrival_time")) - t0) for r in seq]

    # 4. Assegna codici percorso (es. 700, 701... / 1100, 1101... / 200, 201...)
    dest_csv_path = os.path.join(OUT_DIR, "mappa_destinazioni.csv")
    existing_custom = load_custom_routes(dest_csv_path)

    line_num_counter = defaultdict(int)
    ordered_lines = [c for c in TARGET_ORDER if any(k[0] == c for k in patterns)]
    for c in sorted({k[0] for k in patterns}):
        if c not in ordered_lines:
            ordered_lines.append(c)

    dest_rows = []
    export_patterns = []
    txt_summary = ["ELENCO CODICI PERCORSO MODENA (PROVVISORI)", "=" * 80, ""]

    for code in ordered_lines:
        line_patterns = [(k, v) for k, v in patterns.items() if k[0] == code]
        line_patterns.sort(key=lambda item: (-item[1]["trips_count"], item[0][1], min(item[1]["departures"])))
        base_num = extract_line_number(code)
        txt_summary.append(f"LINEA {code}")
        txt_summary.append("-" * 80)

        for v_idx, ((_, dir_id, stop_ids), p) in enumerate(line_patterns, 1):
            var_id = f"V{v_idx:02d}"
            seq_idx = line_num_counter[base_num]
            line_num_counter[base_num] += 1
            default_route_code = f"{base_num}{seq_idx:02d}"

            start_name = stops_info[stop_ids[0]]["stop_name"].upper()
            dest_name = stops_info[stop_ids[-1]]["stop_name"].upper()

            hubs_hit = []
            for sid in stop_ids:
                sname = stops_info[sid]["stop_name"]
                for kw in HUB_KEYWORDS:
                    if kw in sname.upper() and sname not in hubs_hit:
                        hubs_hit.append(sname)

            prev = existing_custom.get((code, var_id), {})
            route_num_code = (prev.get("codice_percorso") or default_route_code).strip()
            r1 = prev.get("display_riga1") if prev else dest_name[:16]
            r2 = prev.get("display_riga2") if prev else ""
            est = prev.get("display_esteso") if prev else dest_name
            interno = prev.get("display_interno") if prev else dest_name

            txt_summary.append(
                f"  Cod. {route_num_code:<4} | {var_id} | Corse:{p['trips_count']:3d} | "
                f"{start_name} -> {dest_name}"
            )

            dest_rows.append({
                "codice_percorso": route_num_code,
                "linea": code,
                "variante_id": var_id,
                "corse_giornaliere": str(p["trips_count"]),
                "partenza_gtfs": start_name,
                "nodi_principali": " -> ".join(hubs_hit),
                "ultima_fermata_gtfs": dest_name,
                "display_riga1": r1,
                "display_riga2": r2,
                "display_esteso": est,
                "display_interno": interno,
            })

            export_patterns.append({
                "codice_percorso": route_num_code,
                "line": code,
                "variant_id": var_id,
                "service_type": "festivo" if code in FESTIVE_LINES else "feriale_ordinario",
                "direction": dir_id,
                "terminus_gtfs": dest_name,
                "trips_count": p["trips_count"],
                "departures": sorted(p["departures"]),
                "stops": [
                    {
                        "stop_id": sid,
                        "stop_name": stops_info[sid]["stop_name"],
                        "offset_sec": sec,
                        "x_m": stops_info[sid]["x_m"],
                        "y_m": stops_info[sid]["y_m"],
                        "tile": f"tile_{stops_info[sid]['tile_x']}_{stops_info[sid]['tile_y']}",
                    }
                    for sid, sec in zip(stop_ids, p["deltas_sec"])
                ],
            })
        txt_summary.append("")

    with open(os.path.join(OUT_DIR, "riepilogo_codici_percorso.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(txt_summary))

    with open(dest_csv_path, "w", encoding="utf-8-sig", newline="") as f:
        fields = [
            "codice_percorso", "linea", "variante_id", "corse_giornaliere",
            "partenza_gtfs", "nodi_principali", "ultima_fermata_gtfs",
            "display_riga1", "display_riga2", "display_esteso", "display_interno",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(dest_rows)

    # 5. Genera Modena.hof (UTF-8) con [addterminus] e [infosystem_trip] per codice percorso
    hof_lines = [
        "[name]",
        "Modena SETA",
        "",
        "[servicetrip]",
        "Fuori Servizio",
        "",
        "stringcount_terminus",
        "6",
        "",
        "stringcount_busstop",
        "4",
        "",
        "[addterminus]",
        "0",
        "FUORI SERVIZIO",
        "FUORI SERVIZIO",
        "FUORI",
        "SERVIZIO",
        "FUORI SERVIZIO",
        "DEPOSITO SANT'ANNA",
        "",
    ]

    for row in dest_rows:
        ident = f"{row['codice_percorso']}_{row['linea']}_{row['variante_id']}"
        hof_lines.extend([
            "[addterminus]",
            row["codice_percorso"],
            ident,
            row["display_esteso"],
            row["display_riga1"],
            row["display_riga2"],
            row["display_esteso"],
            row["display_interno"],
            "",
        ])

    for sid, info in sorted(stops_info.items()):
        sname = info["stop_name"]
        hof_lines.extend([
            "[addbusstop]",
            sid,
            sname,
            sname[:16],
            sname,
            sname,
            "",
        ])

    for pat in export_patterns:
        rc = pat["codice_percorso"]
        desc = f"{pat['line']} ({pat['variant_id']}) -> {pat['terminus_gtfs']}"
        hof_lines.extend([
            "[infosystem_trip]",
            rc,
            desc,
            rc,
            pat["line"],
            "",
        ])
        for st in pat["stops"]:
            hof_lines.extend([
                "[infosystem_busstop]",
                st["stop_id"],
                st["stop_name"],
                "",
            ])

    with open(os.path.join(OUT_DIR, "Modena.hof"), "w", encoding="utf-8") as f:
        f.write("\n".join(hof_lines))

    # 6. Esporta elenchi tile e JSON
    for fname, tset in [
        ("mappa_tile_fase1_core.txt", tiles_fase1_core),
        ("mappa_tile_fase1_con_7F.txt", tiles_fase1_with_7f),
        ("mappa_tile_completa.txt", tiles_all),
    ]:
        with open(os.path.join(OUT_DIR, fname), "w", encoding="utf-8") as f:
            f.write(f"# Totale tile (incluso margine 1 tile): {len(tset)}\n")
            f.write(f"# Origine (0,0) = Stazione FS Modena (UTM32N E={origin_x:.2f}, N={origin_y:.2f})\n\n")
            for tx, ty in sorted(tset):
                f.write(f"tile_{tx}_{ty}.map\n")

    with open(os.path.join(OUT_DIR, "sequenze_percorsi.json"), "w", encoding="utf-8") as f:
        json.dump(export_patterns, f, indent=2, ensure_ascii=False)

    print(f"Fatto! Output salvato in: {os.path.abspath(OUT_DIR)}")
    print(f" - Codici percorso generati : {len(dest_rows)} (vedi 'riepilogo_codici_percorso.txt')")
    print(f" - Fermate valide proiettate: {len(stops_info)}")
    print(f" - Tile Fase 1 (MO7+MO11)   : {len(tiles_fase1_core)} (con MO7F: {len(tiles_fase1_with_7f)})")
    print(f" - Tile rete completa       : {len(tiles_all)}")


if __name__ == "__main__":
    main()