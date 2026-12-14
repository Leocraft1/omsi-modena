import json
import math
import os
import re
import shutil
from collections import defaultdict

OMSI_DIR = "/home/leonardo/Scaricati/OMSI-2-Steam-Edition-SteamRIP/OMSI 2 Steam Edition"
PRIMARY_MAP_DIR = os.path.join(OMSI_DIR, "maps", "Modena")
BACKUP_MAP_DIR = os.path.join(OMSI_DIR, "maps", "Modena_backup_pre_pulizia")

# Eventuali altre copie della mappa usate da openOMSI o dal repo Git
EXTRA_MAP_DIRS = [
    os.path.expanduser("~/.openomsi/content/maps/Modena"),
    "/home/leonardo/Documenti/git-repos/omsi-modena/Modena_openOMSI/maps/Modena",
]

PATTERNS_CANDIDATES = [
    "Modena_openOMSI/sequenze_percorsi.json",
    "/home/leonardo/Documenti/git-repos/omsi-modena/Modena_openOMSI/sequenze_percorsi.json",
]

TILE_SIZE = 300.0
CORRIDOR_RADIUS_M = 280.0  # Mantiene solo i tile entro 280 m dalle linee MO7 / MO11 / MO7F
FASE1_LINES = {"MO7", "MO11", "MO7F"}


def read_text_auto(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16"), True
    return raw.decode("utf-8-sig", errors="replace"), False


def write_utf16_crlf(path, lines):
    out = ("\r\n".join(lines) + "\r\n").encode("utf-16")
    with open(path, "wb") as f:
        f.write(out)


def write_text_auto(path, lines, is_utf16):
    if is_utf16:
        write_utf16_crlf(path, lines)
    else:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")


def index_real_files(base_dir):
    """Indicizza tutti i file reali presenti in OMSI_DIR (chiave lowercase -> percorso relativo reale OMSI)."""
    real_map = {}
    all_sli = []
    for root, _, files in os.walk(base_dir):
        rel_root = os.path.relpath(root, base_dir)
        if rel_root.lower().startswith("maps"):
            continue
        for fn in files:
            rel = fn if rel_root == "." else os.path.join(rel_root, fn)
            omsi_rel = rel.replace("/", "\\")
            real_map[omsi_rel.lower()] = omsi_rel
            if fn.lower().endswith(".sli"):
                all_sli.append(omsi_rel)
    return real_map, sorted(all_sli)


def pick_valid_splines(all_sli):
    """Sceglie due spline reali esistenti sul disco (arteria principale + strada standard)."""
    if not all_sli:
        raise FileNotFoundError(f"Nessun file .sli trovato dentro {OMSI_DIR}")

    def find_match(keywords):
        for kw in keywords:
            for s in all_sli:
                if kw in s.lower():
                    return s
        return all_sli[0]

    wide = find_match([
        "marcel\\str_2spur_11m",
        "str_2spur_11m",
        "str_2spur_10m",
        "seeburger",
        "str_2spur_8m_altonaer",
        "str_2spur",
    ])
    std = find_match([
        "marcel\\str_2spur_8m_altonaer",
        "str_2spur_8m",
        "altonaer",
        "str_2spur",
    ])
    return wide, std


def compute_kept_tiles(existing_tiles):
    """Calcola i soli tile entro CORRIDOR_RADIUS_M dal tracciato MO7 / MO11 / MO7F."""
    patterns_path = next((p for p in PATTERNS_CANDIDATES if os.path.exists(p)), None)
    corridor_points = []

    if patterns_path:
        print(f"Calcolo corridoio da: {patterns_path}", flush=True)
        with open(patterns_path, "r", encoding="utf-8") as f:
            patterns = json.load(f)

        for pat in patterns:
            if pat.get("line") not in FASE1_LINES:
                continue
            stops = pat.get("stops", [])
            for i, st in enumerate(stops):
                x1, y1 = float(st["x_m"]), float(st["y_m"])
                corridor_points.append((x1, y1))
                if st.get("stop_id") == "MO6910":
                    # Include anche il piazzale del Deposito Sant'Anna adiacente a MO6910
                    corridor_points.append((x1 - 60.0, y1 - 25.0))
                if i + 1 < len(stops):
                    x2, y2 = float(stops[i + 1]["x_m"]), float(stops[i + 1]["y_m"])
                    dist = math.hypot(x2 - x1, y2 - y1)
                    steps = max(1, int(math.ceil(dist / 25.0)))
                    for k in range(1, steps):
                        t = k / steps
                        corridor_points.append((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t))
    else:
        print("JSON percorsi non trovato: ricavo il corridoio dagli oggetti fermata nei tile...", flush=True)
        for (tx, ty), fn in existing_tiles.items():
            text, _ = read_text_auto(os.path.join(PRIMARY_MAP_DIR, fn))
            lines = [ln.strip() for ln in text.splitlines()]
            for i, ln in enumerate(lines):
                if ln == "[object]" and i + 6 < len(lines):
                    try:
                        lx = float(lines[i + 4])
                        ly = float(lines[i + 5])
                        corridor_points.append((tx * TILE_SIZE + lx, ty * TILE_SIZE + ly))
                    except ValueError:
                        pass

    if not corridor_points:
        print("ATTENZIONE: nessun punto corridoio trovato, mantengo tutti i tile esistenti.", flush=True)
        return set(existing_tiles.keys())

    kept = set()
    margin_tiles = int(math.ceil(CORRIDOR_RADIUS_M / TILE_SIZE))
    for px, py in corridor_points:
        base_tx = math.floor(px / TILE_SIZE)
        base_ty = math.floor(py / TILE_SIZE)
        for dx in range(-margin_tiles, margin_tiles + 1):
            for dy in range(-margin_tiles, margin_tiles + 1):
                tx, ty = base_tx + dx, base_ty + dy
                if (tx, ty) not in existing_tiles or (tx, ty) in kept:
                    continue
                # Distanza minima dal punto al rettangolo del tile [tx*300, (tx+1)*300]
                min_x, max_x = tx * TILE_SIZE, (tx + 1) * TILE_SIZE
                min_y, max_y = ty * TILE_SIZE, (ty + 1) * TILE_SIZE
                cx = min(max(px, min_x), max_x)
                cy = min(max(py, min_y), max_y)
                if math.hypot(px - cx, py - cy) <= CORRIDOR_RADIUS_M:
                    kept.add((tx, ty))

    return kept


def clean_and_fix_tile(tile_path, real_files, fallback_wide, fallback_std):
    """Pulisce spline duplicate e corregge ogni riferimento .sli / .sco non valido nel tile."""
    text, _ = read_text_auto(tile_path)
    lines = text.splitlines()

    out_lines = []
    seen_splines = set()
    i = 0
    fixed_sli = 0
    fixed_sco = 0
    removed_dups = 0

    while i < len(lines):
        stripped = lines[i].strip()

        # Blocco Spline (opzionalmente preceduto da "Spline Nr. X")
        if stripped.startswith("Spline Nr.") and i + 1 < len(lines) and lines[i + 1].strip() == "[spline]":
            header = lines[i]
            i += 1
            stripped = "[spline]"
        else:
            header = None

        if stripped == "[spline]":
            block = []
            j = i + 1
            while j < len(lines):
                s = lines[j].strip()
                if not s or s.startswith("[") or s.startswith("Spline Nr.") or s.startswith("Object Nr.") or s.startswith("///"):
                    break
                block.append(s)
                j += 1

            sli_idx = next((idx for idx, v in enumerate(block) if v.lower().endswith(".sli")), -1)
            if sli_idx >= 0:
                orig_sli = block[sli_idx]
                real_sli = real_files.get(orig_sli.replace("/", "\\").lower())
                if not real_sli:
                    # Sostituisci con spline reale verificata
                    real_sli = fallback_wide if ("11m" in orig_sli.lower() or "seeburger" in orig_sli.lower()) else fallback_std
                    fixed_sli += 1
                elif real_sli != orig_sli:
                    fixed_sli += 1
                block[sli_idx] = real_sli

                # Controllo duplicati esatti sovrapposti (stessa x, z, y, rot, len)
                if len(block) > sli_idx + 8:
                    sig = (
                        real_sli.lower(),
                        round(float(block[sli_idx + 4]), 1) if is_float(block[sli_idx + 4]) else block[sli_idx + 4],
                        round(float(block[sli_idx + 6]), 1) if is_float(block[sli_idx + 6]) else block[sli_idx + 6],
                        round(float(block[sli_idx + 7]), 0) if is_float(block[sli_idx + 7]) else block[sli_idx + 7],
                        round(float(block[sli_idx + 8]), 1) if is_float(block[sli_idx + 8]) else block[sli_idx + 8],
                    )
                    if sig in seen_splines:
                        removed_dups += 1
                        i = j
                        if i < len(lines) and not lines[i].strip():
                            i += 1
                        continue
                    seen_splines.add(sig)

            if header:
                out_lines.append(header)
            out_lines.append("[spline]")
            out_lines.extend(block)
            i = j
            continue

        # Blocco Object
        if stripped == "[object]":
            out_lines.append(lines[i])
            i += 1
            while i < len(lines):
                s = lines[i].strip()
                if not s or s.startswith("[") or s.startswith("Object Nr.") or s.startswith("Spline Nr."):
                    break
                if s.lower().endswith(".sco"):
                    real_sco = real_files.get(s.replace("/", "\\").lower())
                    if real_sco and real_sco != s:
                        out_lines.append(real_sco)
                        fixed_sco += 1
                        i += 1
                        continue
                out_lines.append(lines[i])
                i += 1
            continue

        out_lines.append(lines[i])
        i += 1

    write_utf16_crlf(tile_path, out_lines)
    return fixed_sli, fixed_sco, removed_dups


def is_float(val):
    try:
        float(val)
        return True
    except ValueError:
        return False


def clean_global_cfg(global_path, kept_tiles, real_files):
    """Rimuove da global.cfg i tile eliminati o duplicati e allinea i percorsi texture/asset."""
    text, _ = read_text_auto(global_path)
    lines = text.splitlines()
    out_lines = []
    i = 0
    seen_map_coords = set()

    while i < len(lines):
        s = lines[i].strip()
        if s == "[map]" and i + 3 < len(lines):
            try:
                tx = int(lines[i + 1].strip())
                ty = int(lines[i + 2].strip())
                fn = lines[i + 3].strip()
                if (tx, ty) in kept_tiles and (tx, ty) not in seen_map_coords:
                    seen_map_coords.add((tx, ty))
                    out_lines.extend(["[map]", str(tx), str(ty), fn])
                i += 4
                if i < len(lines) and not lines[i].strip():
                    out_lines.append("")
                    i += 1
                continue
            except ValueError:
                pass

        if "\\" in s or "/" in s:
            real_asset = real_files.get(s.replace("/", "\\").lower())
            if real_asset and real_asset != s:
                out_lines.append(real_asset)
                i += 1
                continue

        out_lines.append(lines[i])
        i += 1

    # Assicura che tutti i kept_tiles siano elencati in global.cfg
    for tx, ty in sorted(kept_tiles):
        if (tx, ty) not in seen_map_coords:
            out_lines.extend(["", "[map]", str(tx), str(ty), f"tile_{tx}_{ty}.map"])

    write_utf16_crlf(global_path, out_lines)


def main():
    print("=== AVVIO PULIZIA TILE E FIX SPLINE MODENA ===", flush=True)
    if not os.path.isdir(PRIMARY_MAP_DIR):
        raise FileNotFoundError(f"Cartella mappa non trovata: {PRIMARY_MAP_DIR}")

    # 1. Backup di sicurezza
    if not os.path.exists(BACKUP_MAP_DIR):
        print(f"Creo backup in: {BACKUP_MAP_DIR}", flush=True)
        shutil.copytree(PRIMARY_MAP_DIR, BACKUP_MAP_DIR)
    else:
        print(f"Backup già presente in: {BACKUP_MAP_DIR}", flush=True)

    # 2. Indicizza i file realmente installati in OMSI 2
    real_files, all_sli = index_real_files(OMSI_DIR)
    fallback_wide, fallback_std = pick_valid_splines(all_sli)
    print(f"File reali indicizzati in OMSI 2: {len(real_files)} (.sli trovati: {len(all_sli)})", flush=True)
    print(f"  -> Spline arterie principali : {fallback_wide}", flush=True)
    print(f"  -> Spline strade secondarie  : {fallback_std}", flush=True)

    # 3. Trova tutti i tile attuali e calcola il corridoio stretto MO7/MO11
    existing_tiles = {}
    for fn in os.listdir(PRIMARY_MAP_DIR):
        m = re.match(r"^tile_(-?\d+)_(-?\d+)\.map$", fn)
        if m:
            existing_tiles[(int(m.group(1)), int(m.group(2)))] = fn

    kept_tiles = compute_kept_tiles(existing_tiles)
    removed_count = 0
    for coords, fn in list(existing_tiles.items()):
        if coords not in kept_tiles:
            os.remove(os.path.join(PRIMARY_MAP_DIR, fn))
            # Rimuovi anche eventuali file ausiliari del tile (.terrain, .water, ecc.)
            prefix = fn[:-4]
            for aux in os.listdir(PRIMARY_MAP_DIR):
                if aux.startswith(prefix + "."):
                    os.remove(os.path.join(PRIMARY_MAP_DIR, aux))
            removed_count += 1

    print(f"Pulizia tile completata: mantenuti {len(kept_tiles)} tile, eliminati {removed_count} tile fuori corridoio.", flush=True)

    # 4. Ripara spline e oggetti nei tile rimasti
    tot_sli_fixed = 0
    tot_sco_fixed = 0
    tot_dups = 0
    for tx, ty in sorted(kept_tiles):
        tp = os.path.join(PRIMARY_MAP_DIR, f"tile_{tx}_{ty}.map")
        if os.path.exists(tp):
            fs, fo, fd = clean_and_fix_tile(tp, real_files, fallback_wide, fallback_std)
            tot_sli_fixed += fs
            tot_sco_fixed += fo
            tot_dups += fd

    clean_global_cfg(os.path.join(PRIMARY_MAP_DIR, "global.cfg"), kept_tiles, real_files)

    # Allinea anche gli altri file config testuali
    for cfg_name in ("ailists.cfg", "humans.txt", "drivers.txt", "parklist_p.txt"):
        cp = os.path.join(PRIMARY_MAP_DIR, cfg_name)
        if os.path.exists(cp):
            txt, is_u16 = read_text_auto(cp)
            new_lines = []
            for ln in txt.splitlines():
                s = ln.strip()
                real_a = real_files.get(s.replace("/", "\\").lower()) if ("\\" in s or "/" in s) else None
                new_lines.append(real_a if real_a else ln)
            write_text_auto(cp, new_lines, is_u16)

    print(f"Fix completato sui {len(kept_tiles)} tile:", flush=True)
    print(f"  -> Spline mancanti/errate riparate : {tot_sli_fixed}", flush=True)
    print(f"  -> Spline duplicate rimosse        : {tot_dups}", flush=True)
    print(f"  -> Oggetti (.sco) riallineati      : {tot_sco_fixed}", flush=True)

    # 5. Sincronizza anche eventuali cartelle secondarie (openOMSI / repo Git)
    for target_dir in EXTRA_MAP_DIRS:
        parent = os.path.dirname(target_dir)
        if os.path.isdir(parent) and os.path.abspath(target_dir) != os.path.abspath(PRIMARY_MAP_DIR):
            if os.path.islink(target_dir):
                os.unlink(target_dir)
            elif os.path.isdir(target_dir):
                shutil.rmtree(target_dir)
            shutil.copytree(PRIMARY_MAP_DIR, target_dir)
            print(f"Sincronizzata copia mappa anche in: {target_dir}", flush=True)

    print("=== OPERAZIONE TERMINATA CON SUCCESSO ===", flush=True)


if __name__ == "__main__":
    main()