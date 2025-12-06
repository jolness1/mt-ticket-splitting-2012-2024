from pathlib import Path
import pandas as pd
import argparse


def read_csv_to_df(path: Path):
    try:
        return pd.read_csv(path, dtype=str).set_index('county')
    except Exception:
        return pd.DataFrame()


def format_county_name(raw: str) -> str:
    if raw is None:
        return ''
    name = str(raw).replace('_', ' ').strip().upper()
    if name == 'LEWIS CLARK' or name == 'LEWIS_CLARK':
        return 'LEWIS AND CLARK'
    return name


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--splits-file', default='analysis/splits-by-county.csv')
    p.add_argument('--totals-file', default='change/total-votes-by-county.csv')
    p.add_argument('--out-file', default='analysis/pct_split_by_county.csv')
    args = p.parse_args()

    splits_df = read_csv_to_df(Path(args.splits_file))
    totals_df = read_csv_to_df(Path(args.totals_file))

    years = ['2012', '2016', '2020', '2024']

    counties = sorted(set(splits_df.index.tolist()) | set(totals_df.index.tolist()))

    out_path = Path(args.out_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with out_path.open('w', encoding='utf-8', newline='') as f:
        hdr = ['county'] + years
        f.write(','.join(hdr) + '\n')
        for county in counties:
            parts = [format_county_name(county)]
            for y in years:
                s = 0.0
                try:
                    s_val = splits_df.at[county, y] if county in splits_df.index and y in splits_df.columns else None
                    t_val = totals_df.at[county, y] if county in totals_df.index and y in totals_df.columns else None
                    s = float(str(s_val)) if s_val is not None else 0.0
                    t = float(str(t_val)) if t_val is not None else 0.0
                    if t == 0:
                        pct = 0.0
                    else:
                        pct = round(s / t, 4)
                except Exception:
                    pct = 0.0
                parts.append(f"{pct:.4f}")
            f.write(','.join(parts) + '\n')

    print(f"Wrote {out_path}")


if __name__ == '__main__':
    main()
