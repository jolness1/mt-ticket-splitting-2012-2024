from pathlib import Path
import csv
import argparse


def to_float(s):
	try:
		return float(str(s))
	except Exception:
		return 0.0


def format_county_name(raw: str) -> str:
	if raw is None:
		return ''
	# replace underscores with spaces and uppercase
	name = str(raw).replace('_', ' ').strip().upper()
	# special-case Lewis_Clark -> LEWIS AND CLARK
	if name == 'LEWIS CLARK' or name == 'LEWIS_CLARK':
		return 'LEWIS AND CLARK'
	return name


def main():
	p = argparse.ArgumentParser()
	p.add_argument('--input', '-i', default='analysis/pct_split_by_county.csv')
	p.add_argument('--out', '-o', default='analysis/ticket-split-change.csv')
	args = p.parse_args()

	inp = Path(args.input)
	out = Path(args.out)
	out.parent.mkdir(parents=True, exist_ok=True)

	rows = []
	if not inp.exists():
		print('Input not found:', inp)
		return

	with inp.open('r', encoding='utf-8') as f:
		reader = csv.DictReader(f)
		for r in reader:
			county = r.get('county')
			p2012 = to_float(r.get('2012', 0.0))
			p2016 = to_float(r.get('2016', 0.0))
			p2024 = to_float(r.get('2024', 0.0))

			change12_24 = p2024 - p2012
			change16_24 = p2024 - p2016

			pctChange12_24 = 0.0 if p2012 == 0 else change12_24 / p2012
			pctChange16_24 = 0.0 if p2016 == 0 else change16_24 / p2016

			rows.append({
				'county': format_county_name(county),
				'change12-24': f"{round(change12_24, 4):.4f}",
				'pctChange12-24': f"{round(pctChange12_24, 4):.4f}",
				'change16-24': f"{round(change16_24, 4):.4f}",
				'pctChange16-24': f"{round(pctChange16_24, 4):.4f}",
			})

	with out.open('w', encoding='utf-8', newline='') as f:
		hdr = ['county', 'change12-24', 'pctChange12-24', 'change16-24', 'pctChange16-24']
		writer = csv.DictWriter(f, fieldnames=hdr)
		writer.writeheader()
		for r in rows:
			writer.writerow(r)

	print(f"Wrote {out} with {len(rows)} rows")


if __name__ == '__main__':
	main()

