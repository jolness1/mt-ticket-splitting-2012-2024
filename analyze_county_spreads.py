from pathlib import Path
import pandas as pd
import argparse
import re


def to_float(v):
    if v is None:
        return None
    s = str(v).strip()
    if s == '':
        return None
    s = s.replace(',', '')
    try:
        return float(s)
    except Exception:
        return None


def bin_value(v):
    # return bin key
    if v is None:
        return None
    if v < 0:
        return 'negative'
    if v < 3:
        return '0-3'
    if v < 5:
        return '3-5'
    if v < 8:
        return '5-8'
    if v < 10:
        return '8-10'
    if v < 12:
        return '10-12'
    if v < 14:
        return '12-14'
    return '14+'


def precinct_spread_counts(analysis_root: Path, years):
    # bins order
    bins = ['negative', '0-3', '3-5', '5-8', '8-10', '10-12', '12-14', '14+']
    results = {}
    for y in years:
        d = analysis_root / y
        counts = {b: 0 for b in bins}
        total = 0
        if not d.exists():
            results[y] = {**counts, 'total': 0}
            continue
        for f in d.glob('*.csv'):
            try:
                df = pd.read_csv(f, dtype=str)
            except Exception:
                continue
            # find dem column
            dem_col = None
            for c in df.columns:
                if 'dem' in c.lower() and 'pickup' in c.lower():
                    dem_col = c
                    break
            if dem_col is None:
                # try common name
                dem_col = 'demTicketSplitPickup%'

            for _, row in df.iterrows():
                v = to_float(row.get(dem_col))
                bink = bin_value(v)
                if bink:
                    counts[bink] += 1
                total += 1
        results[y] = {**counts, 'total': total}
    return results


def county_spread_counts(change_root: Path):
    # read change/by-county.csv and compute bins for specified columns
    infile = change_root / 'by-county.csv'
    out_rows = {}
    bins = ['negative', '0-3', '3-5', '5-8', '8-10', '10-12', '12-14', '14+']
    keys = ['pctSplit2012', 'pctSplit2016', 'pctChange12-16', 'pctSplit2020', 'pctSplit2024']
    if not infile.exists():
        # return empty counts
        for k in keys:
            out_rows[k] = {b: 0 for b in bins}
            out_rows[k]['total'] = 0
        return out_rows

    df = pd.read_csv(infile, dtype=str)
    total = 0
    # initialize
    for k in keys:
        out_rows[k] = {b: 0 for b in bins}
        out_rows[k]['total'] = 0

    for _, row in df.iterrows():
        total += 1
        for k in keys:
            v = to_float(row.get(k))
            bink = bin_value(v)
            if bink:
                out_rows[k][bink] += 1
            out_rows[k]['total'] += 1

    return out_rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--analysis-root', '-a', default='analysis', help='analysis root')
    p.add_argument('--change-root', '-c', default='change', help='change root')
    args = p.parse_args()

    analysis_root = Path(args.analysis_root)
    change_root = Path(args.change_root)
    change_root.mkdir(parents=True, exist_ok=True)

    years = ['2012', '2016', '2020', '2024']

    precinct_counts = precinct_spread_counts(analysis_root, years)
    # write precinct-spread-numbers.csv
    prec_out = change_root / 'precinct-spread-numbers.csv'
    bins = ['negative', '0-3', '3-5', '5-8', '8-10', '10-12', '12-14', '14+']
    with prec_out.open('w', encoding='utf-8', newline='') as f:
        hdr = ['year'] + bins + ['total']
        f.write(','.join(hdr) + '\n')
        for y in years:
            row = [y] + [str(precinct_counts[y].get(b, 0)) for b in bins] + [str(precinct_counts[y].get('total', 0))]
            f.write(','.join(row) + '\n')

    # county spread counts from change/by-county.csv
    county_counts = county_spread_counts(change_root)
    county_out = change_root / 'county-spread-numbers.csv'
    keys = ['pctSplit2012', 'pctSplit2016', 'pctChange12-16', 'pctSplit2020', 'pctSplit2024']
    with county_out.open('w', encoding='utf-8', newline='') as f:
        hdr = ['year'] + bins + ['total']
        f.write(','.join(hdr) + '\n')
        for k in keys:
            row = [k] + [str(county_counts[k].get(b, 0)) for b in bins] + [str(county_counts[k].get('total', 0))]
            f.write(','.join(row) + '\n')


if __name__ == '__main__':
    main()
