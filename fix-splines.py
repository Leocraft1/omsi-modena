import os
import re

OMSI_DIR = "/home/leonardo/Scaricati/OMSI-2-Steam-Edition-SteamRIP/OMSI 2 Steam Edition"
MAP_DIR = os.path.join(OMSI_DIR, "maps", "Modena")
BROKEN_SLI = r"Splines\Marcel\str_2spur_11m_Seeburger1.sli"


def find_ci_path(base_dir, omsi_rel):
    """Risolve un percorso relativo OMSI (con backslash) sul filesystem Linux case-sensitive."""
    parts = [p for p in omsi_rel.replace("/", "\\").split("\\") if p]
    cur = base_dir
    matched = []
    for part in parts:
        if not os.path.isdir(cur):
            return None
        target = part.lower()
        found = next((e for e in os.listdir(cur) if e.lower() == target), None)
        if found is None:
            return None
        cur = os.path.join(cur, found)
        matched.append(found)
    return "\\".join(matched) if os.path.exists(cur) else None


def find_best_wide_spline(omsi_dir):
    """Cerca in Splines/ una strada larga (11m / 10m / seeburger) realmente presente sul disco."""
    splines_root = os.path.join(omsi_dir, "Splines")
    if not os.path.isdir(splines_root):
        splines_root = os.path.join(omsi_dir, "splines")

    all_sli = []
    for root, _, files in os.walk(splines_root):
        for fn in files:
            if fn.lower().endswith(".sli"):
                rel = os.path.relpath(os.path.join(root, fn), omsi_dir).replace("/", "\\")
                all_sli.append(rel)

    # Priorità: 11m in Marcel -> qualsiasi 11m -> 10m -> altonaer1
    for pattern in ("marcel\\str_2spur_11m", "str_2spur_11m", "str_2spur_10m", "altonaer1"):
        matches = sorted(s for s in all_sli if pattern in s.lower())
        if matches:
            return matches[0]

    if not all_sli:
        raise FileNotFoundError(f"Nessun file .sli trovato in {splines_root}")
    return sorted(all_sli)[0]


def read_text_auto(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16"), True
    return raw.decode("utf-8-sig", errors="replace"), False


def write_text_auto(path, text, is_utf16):
    if is_utf16:
        lines = text.splitlines()
        out = ("\r\n".join(lines) + "\r\n").encode("utf-16")
        with open(path, "wb") as f:
            f.write(out)
    else:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def fix_asset_references(file_path, omsi_dir):
    """Corregge eventuali maiuscole/minuscole dei percorsi OMSI nei file di configurazione."""
    if not os.path.exists(file_path):
        return 0
    text, is_utf16 = read_text_auto(file_path)
    new_lines = []
    fixed = 0
    ext_pattern = re.compile(r"^[A-Za-z0-9_\\/\-\.]+\.(bmp|cfg|otp|bus|hum|sco|sli|ovh)$", re.IGNORECASE)

    for line in text.splitlines():
        stripped = line.strip()
        if ext_pattern.match(stripped) and ("\\" in stripped or "/" in stripped):
            real_rel = find_ci_path(omsi_dir, stripped)
            if real_rel and real_rel != stripped:
                new_lines.append(real_rel)
                fixed += 1
                continue
        new_lines.append(line)

    if fixed:
        write_text_auto(file_path, "\n".join(new_lines) + "\n", is_utf16)
    return fixed


def main():
    if not os.path.isdir(MAP_DIR):
        raise FileNotFoundError(f"Cartella mappa non trovata: {MAP_DIR}")

    replacement_sli = find_best_wide_spline(OMSI_DIR)
    print(f"Spline larga trovata sul disco: {replacement_sli}")

    pattern = re.compile(re.escape(BROKEN_SLI), re.IGNORECASE)
    patched_tiles = 0
    total_replacements = 0

    for fn in sorted(os.listdir(MAP_DIR)):
        if fn.startswith("tile_") and fn.endswith(".map"):
            p = os.path.join(MAP_DIR, fn)
            text, is_utf16 = read_text_auto(p)
            new_text, count = pattern.subn(lambda _: replacement_sli, text)
            if count > 0:
                write_text_auto(p, new_text, is_utf16)
                patched_tiles += 1
                total_replacements += count

    print(f"Tile aggiornati: {patched_tiles} ({total_replacements} spline sistemate)")

    cfg_fixes = 0
    for cfg_name in ("global.cfg", "ailists.cfg", "humans.txt", "drivers.txt", "parklist_p.txt"):
        cfg_fixes += fix_asset_references(os.path.join(MAP_DIR, cfg_name), OMSI_DIR)
    print(f"Riferimenti asset case-sensitive allineati nei file config: {cfg_fixes}")


if __name__ == "__main__":
    main()