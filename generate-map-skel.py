import csv
import json
import math
import os
import shutil
from collections import defaultdict

DATA_DIR = "Modena_openOMSI"
MAP_NAME = "Modena"
MAP_OUT_DIR = os.path.join(DATA_DIR, "maps", MAP_NAME)
TILE_SIZE = 300.0
FASE1_LINES = {"MO7", "MO11", "MO7F"}  # Rimuovi "MO7F" se vuoi solo feriale

# Coordinate GPS reali del piazzale Deposito SETA (Strada Sant'Anna 210)
DEPOSITO_LAT = 44.66140
DEPOSITO_LON = 10.94120

# Capolinea e hub da creare come Entrypoint selezionabili nella Fase 1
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
        f.write(text.encode("utf-16"))  # UTF-16LE con BOM FF FE


def write_utf8(path, lines):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main():
    stops_csv = os.path.join(DATA_DIR, "fermate_coordinate_utm.csv")
    patterns_json = os.path.join(DATA_DIR, "sequenze_percorsi.json")
    if not os.path.exists(stops_csv) or not os.path.exists(patterns_json):
        raise FileNotFoundError(
            "Esegui prima 'prepara_mappa_openomsi.py' per generare i file in Modena_openOMSI/."
        )

    os.makedirs(MAP_OUT_DIR, exist_ok=True)
    os.makedirs(os.path.join(MAP_OUT_DIR, "TTData"), exist_ok=True)
    os.makedirs(os.path.join(MAP_OUT_DIR, "openomsi-realmap"), exist_ok=True)

    # 1. Carica tutte le fermate proiettate e ricava l'origine UTM32N
    stops_by_id = {}
    origin_samples = []
    with open(stops_csv, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            sid = row["stop_id"].strip()
            stops_by_id[sid] = {
                "stop_id": sid,
                "stop_name": row["stop_name"].strip(),
                "lat": float(row["lat"]),
                "lon": float(row["lon"]),
                "x_m": float(row["x_m"]),
                "y_m": float(row["y_m"]),
                "tile_x": int(row["tile_x"]),
                "tile_y": int(row["tile_y"]),
                "local_x": float(row["local_x"]),
                "local_y": float(row["local_y"]),
            }
            if "STAZIONE FS" in row["stop_name"].upper():
                e, n = wgs84_to_utm32n(float(row["lat"]), float(row["lon"]))
                origin_samples.append((e - float(row["x_m"]), n - float(row["y_m"])))

    origin_x = sum(p[0] for p in origin_samples) / len(origin_samples)
    origin_y = sum(p[1] for p in origin_samples) / len(origin_samples)

    # 2. Determina fermate e tile attivi nella Fase 1
    with open(patterns_json, "r", encoding="utf-8") as f:
        patterns = json.load(f)

    fase1_stop_ids = set()
    for pat in patterns:
        if pat["line"] in FASE1_LINES:
            for st in pat["stops"]:
                fase1_stop_ids.add(st["stop_id"])

    tiles = set()
    objects_by_tile = defaultdict(list)
    next_id = 1000

    # 3. Aggiungi Entrypoint Deposito SETA (Strada Sant'Anna 210)
    dep_e, dep_n = wgs84_to_utm32n(DEPOSITO_LAT, DEPOSITO_LON)
    dep_x = round(dep_e - origin_x, 3)
    dep_y = round(dep_n - origin_y, 3)
    dep_tx = math.floor(dep_x / TILE_SIZE)
    dep_ty = math.floor(dep_y / TILE_SIZE)
    dep_lx = round(dep_x - dep_tx * TILE_SIZE, 3)
    dep_ly = round(dep_y - dep_ty * TILE_SIZE, 3)

    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            tiles.add((dep_tx + dx, dep_ty + dy))

    objects_by_tile[(dep_tx, dep_ty)].append({
        "sco": r"Sceneryobjects\Generic\entrypoint_bus.sco",
        "id": next_id,
        "lx": dep_lx,
        "ly": dep_ly,
        "z": 0.0,
        "rot": 180.0,
        "strings": ["Deposito SETA Sant'Anna"],
    })
    next_id += 1

    # 4. Aggiungi fermate bus_stop.sco + Entrypoint sui capolinea e nodi Fase 1
    min_x, max_x = dep_x, dep_x
    min_y, max_y = dep_y, dep_y

    for sid in sorted(fase1_stop_ids):
        info = stops_by_id[sid]
        tx, ty = info["tile_x"], info["tile_y"]
        lx = min(max(info["local_x"], 0.01), TILE_SIZE - 0.01)
        ly = min(max(info["local_y"], 0.01), TILE_SIZE - 0.01)

        min_x = min(min_x, info["x_m"])
        max_x = max(max_x, info["x_m"])
        min_y = min(min_y, info["y_m"])
        max_y = max(max_y, info["y_m"])

        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                tiles.add((tx + dx, ty + dy))

        # Cubo fermata (etichetta = stop_id compatibile con Modena.hof)
        objects_by_tile[(tx, ty)].append({
            "sco": r"Sceneryobjects\Generic\bus_stop.sco",
            "id": next_id,
            "lx": round(lx, 3),
            "ly": round(ly, 3),
            "z": 0.0,
            "rot": 0.0,
            "strings": [
                sid,
                "20",
                "0",
                "20",
                "5",
                "0",
                "0",
            ],
        })
        next_id += 1

        if sid in ENTRYPOINT_STOPS:
            # Piccolo scostamento di 3 m per non sovrapporre il cubo entrypoint al cubo fermata
            ep_lx = min(lx + 3.0, TILE_SIZE - 0.5)
            objects_by_tile[(tx, ty)].append({
                "sco": r"Sceneryobjects\Generic\entrypoint_bus.sco",
                "id": next_id,
                "lx": round(ep_lx, 3),
                "ly": round(ly, 3),
                "z": 0.0,
                "rot": 0.0,
                "strings": [ENTRYPOINT_STOPS[sid]],
            })
            next_id += 1

    # 5. Scrivi tutti i tile_X_Y.map (UTF-16LE)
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
            "///////////////////////////",
            "    Objects",
            "///////////////////////////",
            "",
        ]
        for idx, obj in enumerate(objects_by_tile.get((tx, ty), [])):
            tile_lines.extend([
                f"Object Nr. {idx}",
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

    # 6. Scrivi global.cfg (UTF-16LE)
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
        "Fase 1: Deposito Sant'Anna, Linee MO11, MO7 e MO7F.",
        "[end]",
        "",
        "[version]",
        "14",
        "",
        "[NextIDCode]",
        str(next_id + 10),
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
        "12.000",
        "1.000",
        "",
        "[trafficdensity_passenger]",
        "12.000",
        "1.000",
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
        global_lines.extend([
            "[map]",
            str(tx),
            str(ty),
            f"tile_{tx}_{ty}.map",
            "",
        ])

    write_utf16_crlf(os.path.join(MAP_OUT_DIR, "global.cfg"), global_lines)

    # 7. File standard AI, pedoni, veicoli parcheggiati e targhe (asset base OMSI 2)
    write_utf8(os.path.join(MAP_OUT_DIR, "ailists.cfg"), [
        "[aigroup_2]",
        "NormalCars",
        "",
        r"vehicles\VW_Golf_2\AI_VW_Golf_2.bus",
        r"vehicles\MB_W123_230E\AI_mb_w123_230e.bus",
        "[end]",
        "",
        "[aigroup_2]",
        "SETA_Modena",
        "Modena.hof",
        r"vehicles\MAN_NL_NG\MAN_EN92_main.bus",
        "[end]",
    ])

    write_utf8(os.path.join(MAP_OUT_DIR, "humans.txt"), [
        r"humans\axyz\man01.hum",
        r"humans\axyz\man02.hum",
        r"humans\axyz\woman01.hum",
        r"humans\axyz\woman02.hum",
    ])

    write_utf8(os.path.join(MAP_OUT_DIR, "drivers.txt"), [
        r"humans\axyz\man01.hum",
    ])

    write_utf8(os.path.join(MAP_OUT_DIR, "parklist_p.txt"), [
        r"vehicles\VW_Golf_2\parked_vw_golf_2.sco",
        r"vehicles\MB_W123_230E\parked_mb_w123_230e.sco",
    ])

    write_utf8(os.path.join(MAP_OUT_DIR, "registrations.txt"), [
        "MO 001",
        "MO 002",
        "MO 003",
        "MO 101",
        "MO 102",
        "MO 201",
    ])

    # 8. Pacchetto openomsi-realmap base (UTF-8) per navigatore e mappa città openOMSI
    write_utf8(os.path.join(MAP_OUT_DIR, "openomsi-realmap", "manifest.cfg"), [
        "format = 1",
        "grid = 300",
        "name = Modena SETA",
        "credit = GTFS SETA Modena",
        "north = 0",
    ])

    pad = 1500.0
    x1, x2 = round(min_x - pad, 1), round(max_x + pad, 1)
    y1, y2 = round(min_y - pad, 1), round(max_y + pad, 1)
    cx, cy = round((x1 + x2) / 2.0, 1), round((y1 + y2) / 2.0, 1)
    write_utf8(os.path.join(MAP_OUT_DIR, "openomsi-realmap", "regions.cfg"), [
        "# region = nome | label_x | label_y | box_w | box_h | poligono x,y ...",
        f"region = Modena | {cx} | {cy} | 3000.0 | 400.0 | {x1},{y1} {x2},{y1} {x2},{y2} {x1},{y2}",
    ])

    # Copia Modena.hof nella cartella mappa come riferimento
    hof_src = os.path.join(DATA_DIR, "Modena.hof")
    if os.path.exists(hof_src):
        shutil.copy2(hof_src, os.path.join(MAP_OUT_DIR, "Modena.hof"))

    print(f"Scheletro mappa creato in: {os.path.abspath(MAP_OUT_DIR)}")
    print(f" - Tile generati          : {len(sorted_tiles)}")
    print(f" - Fermate Fase 1 posate  : {len(fase1_stop_ids)}")
    print(f" - Entrypoint creati      : {1 + sum(1 for s in ENTRYPOINT_STOPS if s in fase1_stop_ids)}")
    print(f" - Deposito SETA posato su: tile_{dep_tx}_{dep_ty}.map ({dep_lx}, {dep_ly})")


if __name__ == "__main__":
    main()