from pathlib import Path
import argparse
import csv
import re


def load_precincts_from_file(fpath: Path):
    try:
        with fpath.open('r', encoding='utf-8') as f:
            # read first column values under header 'precinct' or first column
            reader = csv.reader(f)
            hdr = next(reader, None)
            precinct_idx = 0
            if hdr:
                # try to find a precinct-like header
                for i, h in enumerate(hdr):
                    if h and 'precinct' in h.lower():
                        precinct_idx = i
                        break
            names = set()
            for row in reader:
                if len(row) <= precinct_idx:
                    continue
                val = row[precinct_idx].strip()
                if val == '':
                    continue
                names.add(val)
            return names
    except Exception:
        return set()


def gather_output_precincts(output_root: Path):
    # structure: output/{year}/{race}/{county}.csv
    data = {}  # county -> dict of (year,race) -> set(names)
    if not output_root.exists():
        return data
    for year_dir in sorted(output_root.iterdir()):
        if not year_dir.is_dir():
            continue
        year = year_dir.name
        for race_dir in sorted(year_dir.iterdir()):
            if not race_dir.is_dir():
                continue
            race = race_dir.name
            for f in sorted(race_dir.glob('*.csv')):
                county = f.stem
                names = load_precincts_from_file(f)
                data.setdefault(county, {})[(year, race)] = names
    return data


def detect_name_changes(data):
    # for each county, decide baseline: the mode set (most common set by identity)
    results = []
    for county, mapping in data.items():
        # map sets to counts by frozenset
        set_counts = {}
        for key, s in mapping.items():
            fs = frozenset(s)
            set_counts[fs] = set_counts.get(fs, 0) + 1
        if not set_counts:
            continue
        # baseline set is the one with max occurrences
        baseline_fs = max(set_counts.items(), key=lambda kv: kv[1])[0]
        # any (year,race) whose set differs should be reported
        for (year, race), s in mapping.items():
            if frozenset(s) != baseline_fs:
                results.append((county.upper(), year, race))
    return results


def write_results(results, change_root: Path):
    change_root.mkdir(parents=True, exist_ok=True)
    out = change_root / 'name change'
    with out.open('w', encoding='utf-8', newline='') as f:
        for county, year, race in sorted(results):
            f.write(f"{county}-{year}-{race}\n")


def write_versions(data, results, change_root: Path):
    """Write union of precinct name permutations for counties that had name-change results.

    Output file: `change/name_change_versions.txt` with blocks like:
    CARBON:
    P10REDLODGEWARD3
    P11RURALREDLODGE
    ...
    P1
    P10
    ...
    """
    change_root.mkdir(parents=True, exist_ok=True)
    out = change_root / 'name_change_versions.txt'
    # counties to include
    counties = {c for (c, _, _) in results}
    with out.open('w', encoding='utf-8', newline='') as f:
        for county in sorted(counties):
            # original county keys in data may be mixed case; find matching key
            matched = None
            for k in data.keys():
                if k.upper() == county:
                    matched = k
                    break
            if matched is None:
                continue
            # union of all names across (year,race)
            all_names = set()
            for s in data[matched].values():
                all_names.update(s)
            f.write(f"{county}:\n")
            for name in sorted(all_names):
                f.write(f"{name}\n")
            f.write("\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output-root', '-o', default='output', help='Root folder with per-year output CSVs')
    p.add_argument('--change-root', '-c', default='change', help='Folder to write name change file')
    args = p.parse_args()

    output_root = Path(args.output_root)
    change_root = Path(args.change_root)

    data = gather_output_precincts(output_root)
    results = detect_name_changes(data)
    write_results(results, change_root)
    # also write the unioned versions file for counties that had differences
    write_versions(data, results, change_root)
    print(f"Wrote {len(results)} name-change lines to {change_root / 'name change'} and name_change_versions.txt")


if __name__ == '__main__':
    main()
