from pathlib import Path
import re
import argparse
import pandas as pd
import os


def clean_num(x):
	if pd.isna(x):
		return ""
	s = str(x).strip()
	if s == "":
		return ""
	s = s.replace(',', '')
	# If it looks numeric, return as integer string; else return raw
	if re.match(r'^-?\d+(?:\.\d+)?$', s):
		# remove trailing .0 if any
		if s.endswith('.0'):
			s = s[:-2]
		return s
	return s


def split_candidate_cell(cell):
	if pd.isna(cell):
		return ('', '')
	s = str(cell).strip()
	parts = re.split(r'[\r\n]+', s)
	name = parts[0].strip() if len(parts) >= 1 else ''
	party = parts[1].strip() if len(parts) >= 2 else ''
	return (name, party)


def detect_header_row(df):
	# Find row where a cell contains 'Precinct' (case-insensitive) or starts with 'PRECINCT'
	for idx, row in df.iterrows():
		for v in row.values:
			if pd.isna(v):
				continue
			if re.search(r'\bPrecinct\b', str(v), flags=re.IGNORECASE) or re.match(r'^\s*PRECINCT', str(v), flags=re.IGNORECASE):
				return idx
	return None


def parse_and_write(file_path: Path, out_root: Path):
	xf = pd.ExcelFile(file_path)
	fname = file_path.stem
	m = re.match(r'(\d{4})-([^-]+)-precinct-level-results', fname, flags=re.IGNORECASE)
	year = m.group(1) if m else 'unknown'
	race_from_name = m.group(2).lower() if m else 'unknown'

	for sheet in xf.sheet_names:
		try:
			df = pd.read_excel(xf, sheet_name=sheet, header=None, dtype=str)
		except Exception:
			continue

		header_idx = detect_header_row(df)
		if header_idx is None:
			# skip sheets that don't look like precinct tables
			continue
		race_type = race_from_name
		# normalize to safe folder name
		race_type = re.sub(r"[^0-9A-Za-z]+", "_", race_type).strip('_').lower()

		# Candidate cells start after the 'Precinct' column - find its column index
		precinct_col = None
		for c in range(df.shape[1]):
			v = df.iat[header_idx, c]
			if not pd.isna(v) and re.search(r'\bPrecinct\b', str(v), flags=re.IGNORECASE):
				precinct_col = c
				break
		if precinct_col is None:
			precinct_col = 1

		candidate_start = precinct_col + 1

		data_start = None
		party_keywords = re.compile(r'democrat|republican|libertarian|green|independent|constitution|write-in|precinct', flags=re.IGNORECASE)
		for ridx in range(header_idx + 1, len(df)):
			try:
				cell = df.iat[ridx, precinct_col]
			except Exception:
				cell = None
			if pd.isna(cell):
				continue
			s = str(cell).strip()
			if s == '':
				continue
			# treat row as data-start when precinct cell is not a header token (like 'Precinct' or party names)
			if not party_keywords.search(s):
				data_start = ridx
				break
		if data_start is None:
			# fallback: next row after header
			data_start = header_idx + 1

		header_block_rows = list(range(header_idx, data_start))

		def likely_party_token(tok: str) -> bool:
			if tok is None:
				return False
			t = str(tok).strip()
			if t == '':
				return False
			# common party keywords
			if re.search(r'democrat|republican|libertarian|green|independent|constitution|write-in|dem|rep', t, flags=re.IGNORECASE):
				return True
			# short tokens (<30 chars) without digits are likely party labels
			if len(t) < 40 and not re.search(r'\d', t):
				return True
			return False

		parties = []
		for c in range(candidate_start, df.shape[1]):
			col_vals = []
			for r in header_block_rows:
				try:
					v = df.iat[r, c]
				except Exception:
					v = None
				if pd.isna(v):
					continue
				s = str(v).strip()
				if s:
					col_vals.append(s)

			party = ''
			# prefer explicit party from split_candidate_cell if present
			if col_vals:
				# first look for explicit party from any cell
				for v in col_vals:
					name, p = split_candidate_cell(v)
					if p:
						party = p
						break
				# next, look for known party keywords anywhere in the column header block
				if not party:
					for v in col_vals:
						if likely_party_token(v):
							party = v
							break
				# fallback: use last token (probably candidate name)
				if not party:
					party = col_vals[-1]

			party = re.sub(r'\s+', ' ', party).strip()
			parties.append(party if party else f'party_{c - candidate_start + 1}')

		rows_out = []
		for ridx in range(data_start, len(df)):
			row = df.iloc[ridx]
			# precinct is in precinct_col
			precinct = row.iloc[precinct_col] if precinct_col < len(row) else None
			if pd.isna(precinct):
				# skip blank rows
				continue
			precinct_s = str(precinct).strip()
			if precinct_s == '':
				continue
			# stop on 'TOTALS' or similar
			if re.match(r'\s*TOTALS', precinct_s, flags=re.IGNORECASE) or re.match(r'\s*Totals', precinct_s):
				break

			values = []
			for c in range(candidate_start, candidate_start + len(parties)):
				v = row.iloc[c] if c < len(row) else None
				values.append(clean_num(v))

			rows_out.append([precinct_s] + values)

		if not rows_out:
			continue

		safe_sheet = re.sub(r'[\W]+', '_', sheet).strip('_') or sheet
		out_dir = out_root / year / race_type
		out_dir.mkdir(parents=True, exist_ok=True)
		out_file = out_dir / f"{safe_sheet}.csv"

		# write CSV with precinct,party1,party2,... header
		hdr = ['precinct'] + parties
		with out_file.open('w', encoding='utf-8', newline='') as f:
			f.write(','.join([f'"{h}"' for h in hdr]) + '\n')
			for r in rows_out:
				# escape commas in precinct if any
				line = [f'"{r[0]}"'] + [str(x) for x in r[1:]]
				f.write(','.join(line) + '\n')


def main():
	p = argparse.ArgumentParser()
	p.add_argument('--input', '-i', default='raw-xlsx', help='Input folder with .xlsx files')
	p.add_argument('--output', '-o', default='output', help='Output root folder')
	args = p.parse_args()

	inp = Path(args.input)
	out = Path(args.output)
	if not inp.exists():
		print(f'Input folder "{inp}" does not exist')
		return

	xfiles = list(inp.glob('*.xlsx'))
	if not xfiles:
		print('No .xlsx files found in', inp)

	for xf in xfiles:
		try:
			parse_and_write(xf, out)
			print('Processed', xf.name)
		except Exception as e:
			print('Failed', xf.name, e)


if __name__ == '__main__':
	main()

