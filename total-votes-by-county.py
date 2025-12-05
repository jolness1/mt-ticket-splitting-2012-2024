from pathlib import Path
import pandas as pd
import argparse


def total_votes_in_file(path: Path) -> int:
	try:
		df = pd.read_csv(path, dtype=str)
	except Exception:
		return 0
	if df.shape[0] == 0:
		return 0
	cols = list(df.columns)
	precinct_col = None
	for c in cols:
		if c and 'precinct' in c.lower():
			precinct_col = c
			break
	# numeric columns are those not precinct_col
	num_cols = [c for c in cols if c != precinct_col]
	if not num_cols:
		return 0
	# convert columns to numeric after stripping commas
	total = 0
	for c in num_cols:
		ser = df[c].astype(str).str.replace(',', '').str.strip()
		ser = pd.to_numeric(ser, errors='coerce').fillna(0)
		total += int(ser.sum())
	return total


def main():
	p = argparse.ArgumentParser()
	p.add_argument('--output-root', '-o', default='output', help='Root folder with per-year output CSVs')
	p.add_argument('--out-file', '-f', default='change/total-votes-by-county.csv', help='CSV output file')
	args = p.parse_args()

	output_root = Path(args.output_root)
	out_file = Path(args.out_file)
	out_file.parent.mkdir(parents=True, exist_ok=True)

	years = ['2012', '2016', '2020', '2024']

	# collect county names from output folders
	counties = set()
	if output_root.exists():
		for y in years:
			d = output_root / y
			if not d.exists():
				continue
			for race_dir in d.iterdir():
				if not race_dir.is_dir():
					continue
				for f in race_dir.glob('*.csv'):
					counties.add(f.stem)

	rows = []
	for county in sorted(counties):
		vals = {y: 0 for y in years}
		for y in years:
			year_dir = output_root / y
			if not year_dir.exists():
				continue
			best_total = 0
			# iterate races
			for race_dir in year_dir.iterdir():
				if not race_dir.is_dir():
					continue
				f = race_dir / f"{county}.csv"
				if not f.exists():
					continue
				t = total_votes_in_file(f)
				if t > best_total:
					best_total = t
			vals[y] = best_total
		rows.append((county, vals))

	# write CSV
	with out_file.open('w', encoding='utf-8', newline='') as f:
		hdr = ['county'] + years
		f.write(','.join(hdr) + '\n')
		for county, vals in rows:
			line = [county] + [str(vals[y]) for y in years]
			f.write(','.join(line) + '\n')


if __name__ == '__main__':
	main()

