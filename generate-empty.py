import datetime
import json
import math
import os
import shutil

OMSI_DIR = "/home/leonardo/Scaricati/OMSI-2-Steam-Edition-SteamRIP/OMSI 2 Steam Edition"
PRIMARY_MAP_DIR = os.path.join(OMSI_DIR, "maps", "Modena")

EXTRA_MAP_DIRS = [
    os.path.expanduser("~/.openomsi/content/maps/Modena"),
    "/home/leonardo/Documenti/git-repos/omsi-modena/Modena_openOMSI/maps/Modena",
]

PATTERNS_CANDIDATES = [
    "Modena_openOMSI/sequenze_percorsi.json",
    "/home/leonardo/Documenti/git-repos/omsi-modena/Modena_openOMSI/sequenze_percorsi.json",
]

# Parametri griglia (300x300 m centrati su Stazione FS Modena = 0,0)
TILE_SIZE = 300.0
BUFFER_M = 220.0          # Margine attorno al tracciato per includere rotonde e capolinea
SOLO_FASE_1 = True        # True = MO7, MO11, MO7F + Deposito | False = tutte le linee filtrate
FASE1_LINES = {"MO7", "MO11", "MO7F"}

# Coordinate geografiche (WGS84) dell'origine (0, 0) = Stazione FS Modena
ORIGIN_LAT = 44.653639
ORIGIN_LON = 10.920444


def write_utf16_crlf(path, lines):
    content = "\r\n".join(lines) + "\r\n"
    with open(path, "wb") as f:
        f.write(content.encode("utf-16"))


def find_patterns_file():
    for candidate in PATTERNS_CANDIDATES:
        if os.path.exists(candidate):
            return candidate
    raise FileNotFoundError(
        "File 'sequenze_percorsi.json' non trovato. Verifica il percorso in PATTERNS_CANDIDATES."
    )


def find_ci_asset(omsi_dir, omsi_rel):
    parts = [p for p in omsi_rel.replace("/", "\\").split("\\") if p]
    cur = omsi_dir
    matched = []
    for part in parts:
        if not os.path.isdir(cur):
            return omsi_rel
        found = next((e for e in os.listdir(cur) if e.lower() == part.lower()), None)
        if found is None:
            return omsi_rel
        cur = os.path.join(cur, found)
        matched.append(found)
    return "\\".join(matched)


def compute_corridor_tiles(patterns_path):
    with open(patterns_path, "r", encoding="utf-8") as f:
        patterns = json.load(f)

    points = [(0.0, 0.0)]  # Origine Stazione FS
    depot_tile = None

    for pat in patterns:
        if SOLO_FASE_1 and pat.get("line") not in FASE1_LINES:
            continue
        stops = pat.get("stops", [])
        for i, st in enumerate(stops):
            x1, y1 = float(st["x_m"]), float(st["y_m"])
            points.append((x1, y1))

            # Include il piazzale del Deposito SETA adiacente a Strada Sant'Anna (MO6910)
            if st.get("stop_id") == "MO6910":
                dx, dy = x1 - 70.0, y1 - 30.0
                points.append((dx, dy))
                depot_tile = (math.floor(dx / TILE_SIZE), math.floor(dy / TILE_SIZE))

            # Interpolazione ogni 25 m tra fermate consecutive per non lasciare buchi
            if i + 1 < len(stops):
                x2, y2 = float(stops[i + 1]["x_m"]), float(stops[i + 1]["y_m"])
                dist = math.hypot(x2 - x1, y2 - y1)
                steps = max(1, int(math.ceil(dist / 25.0)))
                for k in range(1, steps):
                    t = k / steps
                    points.append((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t))

    tiles = set()
    reach = int(math.ceil(BUFFER_M / TILE_SIZE))

    for px, py in points:
        btx = math.floor(px / TILE_SIZE)
        bty = math.floor(py / TILE_SIZE)
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                tx, ty = btx + dx, bty + dy
                if (tx, ty) in tiles:
                    continue
                min_x, max_x = tx * TILE_SIZE, (tx + 1) * TILE_SIZE
                min_y, max_y = ty * TILE_SIZE, (ty + 1) * TILE_SIZE
                cx = min(max(px, min_x), max_x)
                cy = min(max(py, min_y), max_y)
                if math.hypot(px - cx, py - cy) <= BUFFER_M:
                    tiles.add((tx, ty))

    return sorted(tiles), depot_tile


def write_empty_tile(tile_path):
    lines = [
        "This file was created with OMSI-Editor",
        "",
        "[version]",
        "14",
        "",
        "[NextIDCode]",
        "1",
    ]
    write_utf16_crlf(tile_path, lines)


def write_clean_global_cfg(global_path, tiles, omsi_dir):
    tex_grass = find_ci_asset(omsi_dir, r"texture\gras1.bmp")
    tex_asphalt = find_ci_asset(omsi_dir, r"texture\str_asphdrk.bmp")

    lines = [
        "[name]",
        "Modena",
        "",
        "[friendlyname]",
        "Modena (SETA) - Base OSM",
        "",
        "[description]",
        "Rete urbana SETA Modena (griglia 300x300 m centrata su Stazione FS)",
        "[end]",
        "",
        "[version]",
        "14",
        "",
        "[NextIDCode]",
        "1",
        "",
        "[groundtex]",
        tex_grass,
        tex_grass,
        "1",
        "128",
        "1",
        "",
        "[add_groundtex]",
        tex_asphalt,
        tex_asphalt,
        "1",
        "64",
        "0",
    ]

    for tx, ty in tiles:
        lines.extend([
            "",
            "[map]",
            str(tx),
            str(ty),
            f"tile_{tx}_{ty}.map",
        ])

    write_utf16_crlf(global_path, lines)


def print_ascii_grid(tiles, depot_tile):
    tile_set = set(tiles)
    xs = [t[0] for t in tiles]
    ys = [t[1] for t in tiles]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = max(ys), min(ys)  # top-down

    print("\nDisposizione griglia tile (S = Stazione FS [0,0], D = Deposito Sant'Anna):")
    for ty in range(min_y, max_y - 1, -1):
        row_chars = []
        for tx in range(min_x, max_x + 1):
            if (tx, ty) == (0, 0):
                row_chars.append("S")
            elif depot_tile and (tx, ty) == depot_tile:
                row_chars.append("D")
            elif (tx, ty) in tile_set:
                row_chars.append("#")
            else:
                row_chars.append(".")
        print(f"  Y={ty:>3} | " + " ".join(row_chars))


def main():
    patterns_path = find_patterns_file()
    tiles, depot_tile = compute_corridor_tiles(patterns_path)

    # 1. Backup della cartella esistente
    if os.path.isdir(PRIMARY_MAP_DIR):
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = f"{PRIMARY_MAP_DIR}_backup_{ts}"
        shutil.copytree(PRIMARY_MAP_DIR, backup_dir)
        print(f"Backup salvato in: {backup_dir}")

        # Rimuove solo i vecchi tile, terreni e global.cfg (mantiene ailists.cfg, humans.txt, ecc.)
        for fn in os.listdir(PRIMARY_MAP_DIR):
            if fn.startswith("tile_") or fn == "global.cfg":
                os.remove(os.path.join(PRIMARY_MAP_DIR, fn))
    else:
        os.makedirs(PRIMARY_MAP_DIR, exist_ok=True)

    # 2. Genera i nuovi tile vuoti e global.cfg
    for tx, ty in tiles:
        write_empty_tile(os.path.join(PRIMARY_MAP_DIR, f"tile_{tx}_{ty}.map"))

    write_clean_global_cfg(os.path.join(PRIMARY_MAP_DIR, "global.cfg"), tiles, OMSI_DIR)

    # 3. Sincronizza anche nelle cartelle secondarie (openOMSI / repo Git)
    for target_dir in EXTRA_MAP_DIRS:
        parent = os.path.dirname(target_dir)
        if os.path.isdir(parent) and os.path.abspath(target_dir) != os.path.abspath(PRIMARY_MAP_DIR):
            if os.path.islink(target_dir):
                os.unlink(target_dir)
            elif os.path.isdir(target_dir):
                shutil.rmtree(target_dir)
            shutil.copytree(PRIMARY_MAP_DIR, target_dir)

    # 4. Riepilogo coordinate per l'import OSM di openMapper
    xs = [t[0] for t in tiles]
    ys = [t[1] for t in tiles]
    min_xm, max_xm = min(xs) * TILE_SIZE, (max(xs) + 1) * TILE_SIZE
    min_ym, max_ym = min(ys) * TILE_SIZE, (max(ys) + 1) * TILE_SIZE

    m_per_deg_lat = 111132.0
    m_per_deg_lon = 111320.0 * math.cos(math.radians(ORIGIN_LAT))
    min_lat = ORIGIN_LAT + min_ym / m_per_deg_lat
    max_lat = ORIGIN_LAT + max_ym / m_per_deg_lat
    min_lon = ORIGIN_LON + min_xm / m_per_deg_lon
    max_lon = ORIGIN_LON + max_xm / m_per_deg_lon

    print(f"\nMappa ricreata senza strade in: {PRIMARY_MAP_DIR}")
    print(f"Totale tile generati: {len(tiles)} (griglia X: {min(xs)}..{max(xs)}, Y: {min(ys)}..{max(ys)})")
    print_ascii_grid(tiles, depot_tile)

    print("\nCoordinate utili per l'import OSM di openMapper:")
    print(f"  Origine (0, 0) Stazione FS : Lat {ORIGIN_LAT:.6f}, Lon {ORIGIN_LON:.6f}")
    print(f"  Bounding Box copertura     : Lat [{min_lat:.6f} .. {max_lat:.6f}], Lon [{min_lon:.6f} .. {max_lon:.6f}]")


if __name__ == "__main__":
    main()