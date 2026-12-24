"""Evaluate newer caption data without training on future posts or held-out pages."""
import argparse
from datetime import date
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

REQUIRED = ['post_id', 'page_id', 'published_at', 'caption', 'total_interactions']
OPTIONAL = ['post_type', 'page_likes', 'paid']
CATEGORICAL = ['post_type', 'month', 'weekday', 'hour', 'paid']


def read_posts(path):
    frame = pd.read_csv(path, dtype={key: 'string' for key in ('post_id', 'page_id', 'caption', 'post_type')})
    if missing := set(REQUIRED) - set(frame):
        raise ValueError('Missing columns: ' + ', '.join(sorted(missing)))
    frame = frame[REQUIRED + [key for key in OPTIONAL if key in frame]].copy()
    for key in ('page_id', 'post_id', 'caption'):
        frame[key] = frame[key].fillna('').str.strip()
        if frame[key].eq('').any():
            raise ValueError(f'{key} must be present on every post.')
    if frame.duplicated(['page_id', 'post_id']).any():
        raise ValueError('Duplicate page and post IDs.')
    if 'post_type' in frame:
        frame['post_type'] = frame.post_type.str.strip().str.lower()
        if not frame.post_type.isin(['photo', 'video', 'link', 'status', 'reel', 'post']).all():
            raise ValueError('Unsupported or missing post type in the evaluation data.')
    frame['published_at'] = pd.to_datetime(frame.published_at, errors='raise', utc=True, format='ISO8601')
    if frame.published_at.isna().any():
        raise ValueError('Every post must have an ISO 8601 publication timestamp.')
    for key in (key for key in ('page_likes', 'paid', 'total_interactions') if key in frame):
        values = pd.to_numeric(frame[key], errors='raise').astype(float)
        if not (np.isfinite(values) & (values >= 0) & values.mod(1).eq(0)).all():
            raise ValueError(f'{key} must contain non-negative integers.')
        frame[key] = values
    if 'paid' in frame and not frame.paid.isin([0, 1]).all():
        raise ValueError('paid must be 0 or 1.')
    frame['month'] = frame.published_at.dt.month
    frame['weekday'] = frame.published_at.dt.dayofweek
    frame['hour'] = frame.published_at.dt.hour
    if 'page_likes' in frame:
        frame['log_page_likes'] = np.log1p(frame.page_likes)
    return frame


def ridge(include_caption, categorical, has_page_likes):
    features = [('categories', OneHotEncoder(handle_unknown='ignore'), categorical)]
    if has_page_likes:
        features.append(('likes', StandardScaler(), ['log_page_likes']))
    if include_caption:
        features.append(('caption', TfidfVectorizer(analyzer='char', ngram_range=(1, 4),
                         max_features=12000, sublinear_tf=True), 'caption'))
    return make_pipeline(ColumnTransformer(features), Ridge(alpha=10, solver='lsqr'))


def evaluate(frame, cutoff, held_out_pages):
    cutoff = pd.Timestamp(date.fromisoformat(cutoff), tz='UTC')
    held_out_pages = set(held_out_pages)
    if not held_out_pages or not held_out_pages <= set(frame.page_id):
        raise ValueError('Specify one or more holdout page IDs present in the data.')
    holdout = frame.page_id.isin(held_out_pages)
    earlier = frame.published_at < cutoff
    train = frame[earlier & ~holdout]
    seen_later = frame[~earlier & frame.page_id.isin(train.page_id)]
    unseen_later = frame[~earlier & holdout]
    if train.empty or seen_later.empty or unseen_later.empty:
        raise ValueError('Need earlier training posts and later test posts from both seen and held-out pages.')
    if train.page_id.nunique() < 2:
        raise ValueError('Need at least two training pages in addition to held-out pages.')

    categorical = [key for key in CATEGORICAL if key in train and train[key].nunique() > 1]
    has_page_likes = 'log_page_likes' in train
    if not categorical and not has_page_likes:
        raise ValueError('No varying metadata in the training period for the Ridge baseline.')
    candidates = {
        'median': DummyRegressor(strategy='median'),
        'metadata_ridge': ridge(False, categorical, has_page_likes),
        'caption_ridge': ridge(True, categorical, has_page_likes),
    }
    for model in candidates.values():
        model.fit(train, train.total_interactions)
    cohorts = {}
    for name, test in {'later_seen_pages': seen_later, 'later_held_out_pages': unseen_later}.items():
        columns = ['page_id', 'total_interactions']
        if 'post_type' in test:
            columns.append('post_type')
        results = test[columns].copy()
        for label, model in candidates.items():
            results[label] = np.maximum(0., model.predict(test))
        def score(group):
            return {
                'posts': len(group), 'pages': group.page_id.nunique(),
                'mae': {label: round(float(mean_absolute_error(group.total_interactions, group[label])), 4)
                        for label in candidates},
            }
        errors = results[list(candidates)].sub(results.total_interactions, axis=0).abs()
        page_errors = errors.groupby(results.page_id).mean()
        cohorts[name] = {
            **score(results),
            'page_macro_mae': page_errors.mean().round(4).to_dict(),
            'by_format': {kind: score(group) for kind, group in results.groupby('post_type')}
            if 'post_type' in results else {},
        }
    return {
        'cutoff_utc': cutoff.isoformat(), 'held_out_pages': sorted(held_out_pages),
        'training_posts': len(train), 'training_pages': train.page_id.nunique(),
        'metadata_features': categorical + (['page_likes'] if has_page_likes else []),
        'excluded_posts': len(frame) - len(train) - len(seen_later) - len(unseen_later),
        'cohorts': cohorts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--cutoff', required=True, help='First test day (YYYY-MM-DD, UTC)')
    parser.add_argument('--holdout-page', action='append', required=True)
    parser.add_argument('--output', type=Path, help='Optional path to write the JSON report')
    args = parser.parse_args()
    try:
        report = evaluate(read_posts(args.csv), args.cutoff, args.holdout_page)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    rendered = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(rendered + '\n', encoding='utf-8')
    print(rendered)


if __name__ == '__main__':
    main()
