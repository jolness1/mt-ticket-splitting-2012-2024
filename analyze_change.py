from pathlib import Path
import pandas as pd
import argparse
import re


def clean_precinct_name(s: str) -> str:
    return re.sub(r"\s+", "", str(s).strip())


def to_float(v):
    try:
        if v is None:
            return 0.0
        s = str(v).strip()
        if s == '':
            return 0.0
        return float(s)
    except Exception:
        return 0.0


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--analysis-root', '-a', default='analysis', help='Root folder with per-year analysis CSVs')
    p.add_argument('--out-root', '-o', default='change', help='Output folder for change CSVs')
    args = p.parse_args()

    analysis_root = Path(args.analysis_root)
    out_root = Path(args.out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    years = ['2012', '2016', '2020', '2024']

    counties = set()
    for y in years:
        allf = analysis_root / f"all-{y}.csv"
        if allf.exists():
            try:
                adf = pd.read_csv(allf, dtype=str)
                for _, row in adf.iterrows():
                    counties.add(str(row.get('county')).strip())
            except Exception:
                pass
    if not counties:
        for y in years:
            d = analysis_root / y
            if not d.exists():
                continue
            for f in d.glob('*.csv'):
                counties.add(f.stem)

    by_prec_dir = out_root / 'by-precinct'
    by_prec_dir.mkdir(parents=True, exist_ok=True)

    for county in sorted(counties):
        data = {}
        precincts = set()
        for y in years:
            f = analysis_root / y / f"{county}.csv"
            if not f.exists():
                data[y] = {}
                continue
            df = pd.read_csv(f, dtype=str)
            # find dem column
            colname = None
            for c in df.columns:
                if c.lower().startswith('demticketsplit') or 'dem' in c.lower() and 'pickup' in c.lower():
                    colname = c
                    break
            if colname is None:
                # fallback
                colname = 'demTicketSplitPickup%'
            vals = {}
            for _, row in df.iterrows():
                pk = clean_precinct_name(row.get('precinct') or row.get('Precinct') or '')
                if pk == '':
                    continue
                precincts.add(pk)
                vals[pk] = to_float(row.get(colname, 0.0))
            data[y] = vals

        out_file = by_prec_dir / f"{county}.csv"
        with out_file.open('w', encoding='utf-8', newline='') as f:
            hdr = ['precinct', 'ticketSplitPct2012', 'ticketSplitPct2016', 'pctChange12-16', 'ticketSplitPct2020', 'pctChange16-20', 'ticketSplitPct2024', 'pctChange20-24', 'pctChange12-24']
            f.write(','.join(hdr) + '\n')
            for pk in sorted(precincts):
                v2012 = data.get('2012', {}).get(pk, 0.0)
                v2016 = data.get('2016', {}).get(pk, 0.0)
                v2020 = data.get('2020', {}).get(pk, 0.0)
                v2024 = data.get('2024', {}).get(pk, 0.0)

                c12_16 = round(v2016 - v2012, 2)
                c16_20 = round(v2020 - v2016, 2)
                c20_24 = round(v2024 - v2020, 2)
                c12_24 = round(v2024 - v2012, 2)

                line = [pk, f"{v2012:.2f}", f"{v2016:.2f}", f"{c12_16:.2f}", f"{v2020:.2f}", f"{c16_20:.2f}", f"{v2024:.2f}", f"{c20_24:.2f}", f"{c12_24:.2f}"]
                f.write(','.join(line) + '\n')

    by_county_file = out_root / 'by-county.csv'
    # read all-year aggregated files into dict by year
    all_data = {}
    for y in years:
        f = analysis_root / f"all-{y}.csv"
        if not f.exists():
            all_data[y] = {}
            continue
        df = pd.read_csv(f, dtype=str)
        # detect dem pickup column
        dem_col = None
        for c in df.columns:
            if c.lower().startswith('demticketsplit') or 'dem' in c.lower() and 'pickup' in c.lower():
                dem_col = c
                break
        if dem_col is None:
            dem_col = 'demTicketSplitPickup%'
        vals = {}
        for _, row in df.iterrows():
            county_name = str(row.get('county') or '').strip()
            if county_name == '':
                continue
            vals[county_name] = to_float(row.get(dem_col, 0.0))
        all_data[y] = vals

    # union of county names
    county_names = set()
    for y in years:
        county_names.update(all_data.get(y, {}).keys())

    with by_county_file.open('w', encoding='utf-8', newline='') as f:
        hdr = ['county', 'pctSplit2012', 'pctSplit2016', 'pctChange12-16', 'pctSplit2020', 'pctChange16-20', 'pctSplit2024', 'pctChange20-24', 'pctChange12-24']
        f.write(','.join(hdr) + '\n')
        for county in sorted(county_names):
            v2012 = all_data.get('2012', {}).get(county, 0.0)
            v2016 = all_data.get('2016', {}).get(county, 0.0)
            v2020 = all_data.get('2020', {}).get(county, 0.0)
            v2024 = all_data.get('2024', {}).get(county, 0.0)

            c12_16 = round(v2016 - v2012, 2)
            c16_20 = round(v2020 - v2016, 2)
            c20_24 = round(v2024 - v2020, 2)
            c12_24 = round(v2024 - v2012, 2)

            line = [county, f"{v2012:.2f}", f"{v2016:.2f}", f"{c12_16:.2f}", f"{v2020:.2f}", f"{c16_20:.2f}", f"{v2024:.2f}", f"{c20_24:.2f}", f"{c12_24:.2f}"]
            f.write(','.join(line) + '\n')


if __name__ == '__main__':
    main()
