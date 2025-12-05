from pathlib import Path
import pandas as pd
import argparse


def to_int_safe(x):
    try:
        if pd.isna(x):
            return 0
        s = str(x).strip()
        if s == '':
            return 0
        s = s.replace(',', '')
        return int(float(s))
    except Exception:
        return 0


def sum_party_totals(path: Path):
    """Return dict of party -> total votes by summing numeric columns across rows."""
    if not path.exists():
        return {}
    try:
        df = pd.read_csv(path, dtype=str)
    except Exception:
        return {}
    df = df.fillna('')
    # detect precinct-like column index
    precinct_col = None
    for c in df.columns:
        if 'precinct' in c.lower():
            precinct_col = c
            break
    parties = [c for c in df.columns if c != precinct_col]
    totals = {}
    for p in parties:
        ser = df[p].astype(str).str.replace(',', '').str.strip()
        nums = pd.to_numeric(ser, errors='coerce').fillna(0).astype(int)
        totals[p] = int(nums.sum())
    return totals


def find_comparator_dir(year_dir: Path):
    for c in ['senatorial', 'gubernatorial']:
        d = year_dir / c
        if d.exists():
            return d
    return None


def compute_signed_gain(county, pres_totals, comp_totals):
    dem = 0
    rep = 0
    # case-insensitive lookup
    for k, v in pres_totals.items():
        if 'dem' in k.lower():
            dem -= 0  # ensure variable exists
    # get values
    for k, v in comp_totals.items():
        pass
    # get democrat and republican values from either totals dict
    def get_party(d, key_sub):
        for k, v in d.items():
            if key_sub in k.lower():
                return v
        return 0

    pres_dem = get_party(pres_totals, 'dem')
    pres_rep = get_party(pres_totals, 'rep') or get_party(pres_totals, 'gop')
    comp_dem = get_party(comp_totals, 'dem')
    comp_rep = get_party(comp_totals, 'rep') or get_party(comp_totals, 'gop')

    dem_diff = comp_dem - pres_dem
    rep_diff = comp_rep - pres_rep

    signed = 0
    if dem_diff <= 0 and rep_diff <= 0:
        signed = 0
    else:
        if dem_diff >= rep_diff:
            signed = dem_diff
        else:
            signed = -rep_diff
    return signed


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output-root', '-o', default='output', help='Root with per-year output CSVs')
    p.add_argument('--out-file', '-f', default='analysis/splits-by-county.csv', help='Output CSV file')
    args = p.parse_args()

    output_root = Path(args.output_root)
    out_file = Path(args.out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    years = ['2012', '2016', '2020', '2024']

    # collect counties from presidential folders
    counties = set()
    for y in years:
        d = output_root / y / 'presidential'
        if not d.exists():
            continue
        for f in d.glob('*.csv'):
            counties.add(f.stem)

    rows = []
    for county in sorted(counties):
        row = {y: 0 for y in years}
        for y in years:
            year_dir = output_root / y
            pres_file = year_dir / 'presidential' / f"{county}.csv"
            if not pres_file.exists():
                continue
            comp_dir = find_comparator_dir(year_dir)
            if comp_dir is None:
                continue
            comp_file = comp_dir / f"{county}.csv"
            if not comp_file.exists():
                continue
            pres_totals = sum_party_totals(pres_file)
            comp_totals = sum_party_totals(comp_file)
            signed = compute_signed_gain(county, pres_totals, comp_totals)
            row[y] = signed
        rows.append((county, row))

    with out_file.open('w', encoding='utf-8', newline='') as f:
        hdr = ['county'] + years
        f.write(','.join(hdr) + '\n')
        for county, r in rows:
            line = [county] + [str(r[y]) for y in years]
            f.write(','.join(line) + '\n')

    print(f"Wrote {out_file} with {len(rows)} counties")


if __name__ == '__main__':
    main()
