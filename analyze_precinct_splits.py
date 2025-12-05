from pathlib import Path
import pandas as pd
import argparse
import re


def clean_precinct_name(s: str) -> str:
    return re.sub(r"\s+", "", str(s).strip())


def to_int(v):
    if pd.isna(v):
        return 0
    s = str(v).strip()
    if s == '':
        return 0
    s = s.replace(',', '')
    try:
        return int(float(s))
    except Exception:
        return 0


def analyze_year(year_dir: Path, out_root: Path):
    pres_dir = year_dir / 'presidential'
    if not pres_dir.exists():
        return

    # choose comparator race dirs (prefer 'senatorial', else 'gubernatorial')
    candidates = ['senatorial', 'gubernatorial']
    comparator_dir = None
    for c in candidates:
        d = year_dir / c
        if d.exists():
            comparator_dir = d
            break
    if comparator_dir is None:
        return

    out_year_dir = out_root / year_dir.name
    out_year_dir.mkdir(parents=True, exist_ok=True)

    for pres_file in sorted(pres_dir.glob('*.csv')):
        county = pres_file.stem
        comp_file = comparator_dir / f"{county}.csv"
        if not comp_file.exists():
            # no comparator data for this county
            continue

        pres_df = pd.read_csv(pres_file, dtype=str)
        comp_df = pd.read_csv(comp_file, dtype=str)

        pres_df.columns = [c.strip() for c in pres_df.columns]
        comp_df.columns = [c.strip() for c in comp_df.columns]

        pres_df['precinct'] = pres_df['precinct'].astype(str).map(lambda x: str(x).strip())
        comp_df['precinct'] = comp_df['precinct'].astype(str).map(lambda x: str(x).strip())

        pres_df['precinct_key'] = pres_df['precinct'].map(clean_precinct_name)
        comp_df['precinct_key'] = comp_df['precinct'].map(clean_precinct_name)

        pres_df = pres_df.set_index('precinct_key')
        comp_df = comp_df.set_index('precinct_key')

        pres_parties = [c for c in pres_df.columns if c != 'precinct']
        comp_parties = [c for c in comp_df.columns if c != 'precinct']
        parties = []
        for p in pres_parties:
            if p not in parties:
                parties.append(p)
        for p in comp_parties:
            if p not in parties:
                parties.append(p)

        rows = []
        # accumulate county totals for aggregation
        county_pres_totals = {p: 0 for p in parties}
        county_comp_totals = {p: 0 for p in parties}
        for pk in sorted(set(pres_df.index).intersection(set(comp_df.index))):
            pres_row = pres_df.loc[pk]
            comp_row = comp_df.loc[pk]

            diffs = {}
            pres_total = 0
            comp_total = 0
            for p in parties:
                pres_v = to_int(pres_row.get(p, 0)) if p in pres_row.index else to_int(pres_row.get(p)) if p in pres_row else 0
                comp_v = to_int(comp_row.get(p, 0)) if p in comp_row.index else to_int(comp_row.get(p)) if p in comp_row else 0
                dif = comp_v - pres_v
                diffs[p] = dif
                pres_total += pres_v
                comp_total += comp_v
                # add to county totals
                county_pres_totals[p] = county_pres_totals.get(p, 0) + pres_v
                county_comp_totals[p] = county_comp_totals.get(p, 0) + comp_v

            # positive => Democrats gained relative to presidential; negative => Republicans gained
            dem_diff = diffs.get('Democrat', 0)
            rep_diff = diffs.get('Republican', 0)

            signed_gain = 0
            # if both gains are <= 0, no pickup
            if dem_diff <= 0 and rep_diff <= 0:
                signed_gain = 0
            else:
                # prefer the larger absolute gain; sign positive for Dem, negative for Rep
                if dem_diff >= rep_diff:
                    signed_gain = dem_diff
                else:
                    signed_gain = -rep_diff

            denom = max(pres_total, comp_total)
            if denom <= 0:
                dem_pct = 0.0
            else:
                dem_pct = round((signed_gain / denom) * 100.0 + 1e-9, 2)

            # Build output row: precinct (no spaces), diffs in parties order, dem_pct
            precinct_out = clean_precinct_name(pres_df.loc[pk]['precinct'])
            diffs_list = [str(diffs.get(p, 0)) for p in parties]
            rows.append([precinct_out] + diffs_list + [f"{dem_pct:.2f}"])

        # write analysis CSV
        out_file = out_year_dir / f"{county}.csv"
        with out_file.open('w', encoding='utf-8', newline='') as f:
            hdr = ['precinct'] + parties + ['demTicketSplitPickup%']
            f.write(','.join(hdr) + '\n')
            for r in rows:
                f.write(','.join(r) + '\n')

        # prepare county-level row
        # compute diffs per party at county level
        county_diffs = {p: county_comp_totals.get(p, 0) - county_pres_totals.get(p, 0) for p in parties}
        county_pres_total_all = sum(county_pres_totals.get(p, 0) for p in parties)
        county_comp_total_all = sum(county_comp_totals.get(p, 0) for p in parties)

        dem_diff_c = county_diffs.get('Democrat', 0)
        rep_diff_c = county_diffs.get('Republican', 0)
        signed_gain_c = 0
        if dem_diff_c <= 0 and rep_diff_c <= 0:
            signed_gain_c = 0
        else:
            if dem_diff_c >= rep_diff_c:
                signed_gain_c = dem_diff_c
            else:
                signed_gain_c = -rep_diff_c

        denom_c = max(county_pres_total_all, county_comp_total_all)
        if denom_c <= 0:
            dem_pct_c = 0.0
        else:
            dem_pct_c = round((signed_gain_c / denom_c) * 100.0 + 1e-9, 2)

        # store county aggregate for later writing of all-{year}.csv
        if 'county_aggregates' not in globals():
            globals()['county_aggregates'] = {}
        # ensure there's a dict per year
        yname = year_dir.name
        if yname not in globals()['county_aggregates']:
            globals()['county_aggregates'][yname] = []
        globals()['county_aggregates'][yname].append({'county': county, 'parties': parties, 'pres': county_pres_totals, 'comp': county_comp_totals, 'dem_pct': dem_pct_c})


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output-root', '-o', default='output', help='Root folder where normalized CSVs live')
    p.add_argument('--analysis-root', '-a', default='analysis', help='Root folder to write analysis CSVs')
    args = p.parse_args()

    out_root = Path(args.output_root)
    analysis_root = Path(args.analysis_root)

    if not out_root.exists():
        print('Output folder not found:', out_root)
        return

    for year_dir in sorted(out_root.iterdir()):
        if not year_dir.is_dir():
            continue
        analyze_year(year_dir, analysis_root)

    # after processing all years, write aggregated county files per year into analysis_root
    if 'county_aggregates' in globals():
        for y, items in globals()['county_aggregates'].items():
            all_fname = analysis_root / f"all-{y}.csv"
            # union of all parties across counties for this year
            all_parties = []
            for it in items:
                for p in it['parties']:
                    if p not in all_parties:
                        all_parties.append(p)

            with all_fname.open('w', encoding='utf-8', newline='') as f:
                hdr = ['county'] + all_parties + ['demTicketSplitPickup%']
                f.write(','.join(hdr) + '\n')
                for it in sorted(items, key=lambda x: x['county']):
                    county = it['county']
                    parts = [str(it['pres'].get(p, 0) + 0) for p in all_parties]
                    line = [county] + parts + [f"{it['dem_pct']:.2f}"]
                    f.write(','.join(line) + '\n')


if __name__ == '__main__':
    main()
