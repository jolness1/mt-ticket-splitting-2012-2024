from pathlib import Path
import pandas as pd
import argparse


def read_df(path: Path):
    try:
        return pd.read_csv(path, dtype=str).set_index('county')
    except Exception:
        return pd.DataFrame()


def to_float_safe(x):
    try:
        return float(str(x))
    except Exception:
        return 0.0


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--splits', default='analysis/splits-by-county.csv')
    p.add_argument('--totals', default='change/total-votes-by-county.csv')
    p.add_argument('--out', default='analysis/statewide_split_history.csv')
    args = p.parse_args()

    splits_df = read_df(Path(args.splits))
    totals_df = read_df(Path(args.totals))

    years = ['2012', '2016', '2020', '2024']

    out_rows = []
    for y in years:
        # sum splits across counties
        split_sum = 0.0
        if y in splits_df.columns:
            for v in splits_df[y].fillna('0'):
                split_sum += to_float_safe(v)
        # sum totals across counties
        total_sum = 0.0
        if y in totals_df.columns:
            for v in totals_df[y].fillna('0'):
                total_sum += to_float_safe(v)

        pct = 0.0
        if total_sum != 0:
            pct = round(split_sum / total_sum, 4)

        out_rows.append({'year': y, 'splitTicket': int(round(split_sum)), 'totalVotes': int(round(total_sum)), 'splitTicketPercent': f"{pct:.4f}"})

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df_out = pd.DataFrame(out_rows)
    df_out.to_csv(out_path, index=False)
    print(f"Wrote {out_path}")


if __name__ == '__main__':
    main()
