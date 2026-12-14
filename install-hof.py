import csv
import json
import os
import re

OMSI_DIR = "/home/leonardo/Scaricati/OMSI-2-Steam-Edition-SteamRIP/OMSI 2 Steam Edition"

DATA_CANDIDATES = [
    "Modena_openOMSI",
    "/home/leonardo/Documenti/git-repos/omsi-modena/Modena_openOMSI",
]

EXTRA_VEHICLES_DIRS = [
    os.path.expanduser("~/.openomsi/content/vehicles"),
]


def find_data_dir():
    for d in DATA_CANDIDATES:
        if os.path.exists(os.path.join(d, "sequenze_percorsi.json")):
            return d
    raise FileNotFoundError("Cartella 'Modena_openOMSI' con 'sequenze_percorsi.json' non trovata.")


def write_utf16_crlf(path, lines):
    text = "\r\n".join(lines) + "\r\n"
    with open(path, "wb") as f:
        f.write(text.encode("utf-16"))


def extract_numeric_line(line_code):
    m = re.search(r"\d+", line_code)
    return m.group() if m else line_code


def build_hof_lines(data_dir):
    dest_csv = os.path.join(data_dir, "mappa_destinazioni.csv")
    patterns_json = os.path.join(data_dir, "sequenze_percorsi.json")

    with open(dest_csv, "r", encoding="utf-8-sig", newline="") as f:
        dest_rows = list(csv.DictReader(f))

    with open(patterns_json, "r", encoding="utf-8") as f:
        patterns = json.load(f)

    # Raccoglie tutte le fermate univoche dalle sequenze
    stops_map = {}
    for pat in patterns:
        for st in pat["stops"]:
            stops_map[st["stop_id"]] = st["stop_name"]

    hof = [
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
        rc = row["codice_percorso"].strip()
        ident = f"{rc}_{row['linea'].strip()}_{row['variante_id'].strip()}"
        est = row["display_esteso"].strip()
        r1 = row["display_riga1"].strip()
        r2 = row["display_riga2"].strip()
        interno = row["display_interno"].strip()

        hof.extend([
            "[addterminus]",
            rc,
            ident,
            est,
            r1,
            r2,
            est,
            interno,
            "",
        ])

    for sid, sname in sorted(stops_map.items()):
        clean_name = " ".join(sname.split())
        hof.extend([
            "[addbusstop]",
            sid,
            clean_name,
            clean_name[:16],
            clean_name,
            clean_name,
            "",
        ])

    for pat in patterns:
        rc = pat["codice_percorso"].strip()
        line_num = extract_numeric_line(pat["line"])
        desc = f"{pat['line']} ({pat['variant_id']}) -> {pat['terminus_gtfs']}"
        hof.extend([
            "[infosystem_trip]",
            rc,
            desc,
            rc,
            line_num,
            "",
        ])
        for st in pat["stops"]:
            hof.extend([
                "[infosystem_busstop]",
                st["stop_id"],
                " ".join(st["stop_name"].split()),
                "",
            ])

    return hof


def find_vehicle_folders_with_hof(vehicles_root):
    targets = []
    if not os.path.isdir(vehicles_root):
        return targets
    for entry in sorted(os.listdir(vehicles_root)):
        sub = os.path.join(vehicles_root, entry)
        if not os.path.isdir(sub):
            continue
        has_hof = any(fn.lower().endswith(".hof") for fn in os.listdir(sub))
        if has_hof:
            targets.append(sub)
    return targets


def main():
    data_dir = find_data_dir()
    hof_lines = build_hof_lines(data_dir)

    # 1. Salva copia master in Modena_openOMSI e nella cartella mappa
    master_paths = [
        os.path.join(data_dir, "Modena.hof"),
        os.path.join(OMSI_DIR, "maps", "Modena", "Modena.hof"),
    ]
    for mp in master_paths:
        if os.path.isdir(os.path.dirname(mp)):
            write_utf16_crlf(mp, hof_lines)

    # 2. Trova la cartella Vehicles in OMSI 2 (case-insensitive)
    vehicles_dirs = []
    if os.path.isdir(OMSI_DIR):
        for entry in os.listdir(OMSI_DIR):
            if entry.lower() == "vehicles":
                vehicles_dirs.append(os.path.join(OMSI_DIR, entry))
    vehicles_dirs.extend(EXTRA_VEHICLES_DIRS)

    installed_count = 0
    for vroot in vehicles_dirs:
        for bus_dir in find_vehicle_folders_with_hof(vroot):
            dest_hof = os.path.join(bus_dir, "Modena.hof")
            write_utf16_crlf(dest_hof, hof_lines)
            print(f"  -> Installato in: {dest_hof}")
            installed_count += 1

    print(f"\nFatto! 'Modena.hof' (UTF-16LE) installato in {installed_count} cartelle autobus.")


if __name__ == "__main__":
    main()