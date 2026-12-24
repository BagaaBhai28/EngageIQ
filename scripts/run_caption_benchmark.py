"""Normalize public Facebook samples and rerun the caption ablation.

Download the two source files from the publishers listed in the guide.
This script writes aggregate metrics only.
"""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from ml.evaluate_captions import evaluate, read_posts


def normalize_topposts(path):
    # Imported only for the reference workbook, outside the web app.
    from openpyxl import load_workbook

    book = load_workbook(path, data_only=True)
    try:
        cells = list(book['Top 10 Posts'].iter_rows(min_row=2, max_col=12))
        rows = [[cell.value for cell in row] for row in cells]
        post_links = [row[11].hyperlink.target if row[11].hyperlink else None for row in cells]
    finally:
        book.close()
    return pd.DataFrame({
        'post_id': post_links,
        'page_id': [row[7] for row in rows],
        'published_at': [row[1].date().isoformat() for row in rows],
        'caption': [row[4] for row in rows],
        'total_interactions': [row[8] + row[9] for row in rows],
    })


def normalize_brightdata(path):
    rows = pd.read_csv(path, dtype={'post_id': 'string', 'profile_id': 'string'})
    return pd.DataFrame({
        'post_id': rows.post_id,
        'page_id': rows.profile_id,
        'published_at': rows.date_posted.str.strip('"'),
        'caption': rows.content,
        'post_type': rows.post_type,
        'total_interactions': rows[['likes', 'num_comments', 'num_shares']].sum(axis=1, min_count=3),
    })


def run(path, normalizer, cutoff, earliest=None):
    source = normalizer(path)
    columns = ['post_id', 'page_id', 'caption']
    for column in columns:
        source[column] = source[column].astype('string').str.strip()
    source['published_at'] = pd.to_datetime(source.published_at, utc=True, format='ISO8601', errors='coerce')
    complete = source.dropna(subset=columns + ['published_at', 'total_interactions'])
    complete = complete[complete[columns].ne('').all(axis=1)]
    eligible = complete if earliest is None else complete[complete.published_at >= earliest]
    # Use the earliest copy so an identical caption never crosses a split.
    fingerprint = eligible.caption.str.casefold().str.replace(r'\s+', ' ', regex=True)
    deduped = (eligible.assign(normalized_caption=fingerprint)
               .sort_values(['published_at', 'post_id', 'page_id'])
               .drop_duplicates('post_id').drop_duplicates('normalized_caption')
               .drop(columns='normalized_caption'))
    with TemporaryDirectory() as tmp:
        csv = Path(tmp) / 'input.csv'
        deduped.to_csv(csv, index=False)
        frame = read_posts(csv)
    first_test = pd.Timestamp(cutoff, tz='UTC')
    if earliest is None:
        held_out = [page for page in frame.page_id.unique()
                    if int(hashlib.sha256(page.encode('utf-8')).hexdigest()[:8], 16) % 5 == 0]
        rule = 'SHA-256 first eight hex digits modulo 5 equals zero'
    else:
        held_out = sorted(set(frame.page_id) - set(frame.loc[frame.published_at < first_test, 'page_id']))
        rule = 'All pages whose first eligible post falls on or after the cutoff'
    results = evaluate(frame, cutoff, held_out)
    return {
        'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'source_rows': len(source),
        'incomplete_rows': len(source) - len(complete),
        'older_rows': len(complete) - len(eligible),
        'duplicate_rows': len(eligible) - len(deduped),
        'retained_rows': len(frame),
        'retained_pages': frame.page_id.nunique(),
        'first_date': str(frame.published_at.min().date()),
        'last_date': str(frame.published_at.max().date()),
        'holdout_rule': rule,
        **results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topposts', type=Path, required=True)
    parser.add_argument('--brightdata', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = {
        'topposts': run(args.topposts, normalize_topposts, '2022-03-19'),
        'brightdata': run(args.brightdata, normalize_brightdata, '2024-01-01', '2023-01-01'),
    }
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
