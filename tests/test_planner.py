import json
from io import BytesIO

import pytest

from backend import create_app
from backend.data import load_live
from ml.evaluate_captions import evaluate, read_posts


@pytest.fixture
def app(tmp_path):
    return create_app({'TESTING': True, 'SECRET_KEY': 'planner-test',
                       'DATABASE': str(tmp_path / 'planner.sqlite'),
                       'UPLOAD_FOLDER': str(tmp_path / 'uploads'),
                       'OPENAI_API_KEY': '', 'ENGAGEIQ_AI_MODEL': ''})


def plan(**changes):
    scenario = {'Page total likes': 120000, 'Type': 'Photo', 'Category': 2,
                'Post Month': 10, 'Post Weekday': 5, 'Post Hour': 18, 'Paid': 0}
    return dict({'draft': 'Our new collection arrives Thursday.',
                 'a': scenario, 'b': dict(scenario, Type='Video')}, **changes)


def test_plan_evidence_and_saved_snapshot(app):
    client = app.test_client()
    result = client.post('/api/plans/compare', json=plan()).json['data']
    a, b = result['comparison']['scenarios']
    data = load_live()
    for side in (a, b):
        evidence = side['evidence']
        posts = data[data.status_type == side['inputs']['Type'].lower()]
        if evidence['scope'] != 'Format only':
            posts = posts[posts.publication_day == 3]
        if evidence['scope'].startswith('Format,'):
            posts = posts[posts.publication_hour >= 18]
        assert evidence['posts'] == len(posts)
        assert evidence['median'] == posts.total_interactions.median()

    save = {'title': 'Collection launch', 'receipt': result['receipt']}
    assert app.test_client().post('/api/plans', json=save).status_code == 400
    saved = client.post('/api/plans', json=save).json['data']
    assert client.post('/api/plans', json=save).json['data'] == saved
    assert client.get('/api/plans').json['data']['items'] == [saved]
    assert client.get('/api/plans/' + saved['id']).json['data']['comparison'] == result['comparison']
    assert app.test_client().get('/api/plans/' + saved['id']).status_code == 404
    assert client.get('/api/history').json['data'] == []
    restarted = create_app({key: app.config[key] for key in ('TESTING', 'SECRET_KEY', 'DATABASE', 'UPLOAD_FOLDER')}).test_client()
    restarted.set_cookie('session', client.get_cookie('session').value)
    assert restarted.get('/api/plans/' + saved['id']).status_code == 200


def test_sparse_upload_and_invalid_dates(app):
    client = app.test_client()
    csv = b'post_type,post_date,comments,shares,likes\nphoto,2020-01-01,3,5,9\nvideo,2020-01-02,4,6,10\n'
    assert client.post('/api/upload', data={'file': (BytesIO(csv), 'posts.csv')}).status_code == 200
    compare = client.post('/api/plans/compare', json=plan(dataset='uploaded', end='2020-01-01', use_ai=True))
    snapshot = compare.json['data']['comparison']
    assert snapshot['feedback_mode'] == 'fallback'
    assert snapshot['matched_date_range'] == ['2020-01-01', '2020-01-01']
    assert [side['evidence']['posts'] for side in snapshot['scenarios']] == [1, 0]
    assert all(side['evidence']['median'] is None for side in snapshot['scenarios'])
    assert client.post('/api/plans/compare', json=plan(start='2020-03-01', end='2020-01-01')).status_code == 400


def test_ai_editor_accepts_only_verified_excerpts(app, monkeypatch):
    from backend import planner

    config = {key: app.config[key] for key in ('TESTING', 'SECRET_KEY', 'DATABASE', 'UPLOAD_FOLDER')}
    client = create_app(dict(config, OPENAI_API_KEY='test', ENGAGEIQ_AI_MODEL='test-model')).test_client()
    sent = []

    def fake_provider(req, timeout):
        sent.append(json.loads(req.data))
        excerpt = 'new collection' if len(sent) == 1 else 'invented excerpt'
        review = json.dumps({'feedback': [{'action': 'detail', 'excerpt': excerpt}]})
        return BytesIO(json.dumps({'status': 'completed', 'output': [
            {'content': [{'type': 'output_text', 'text': review}]}
        ]}).encode())

    monkeypatch.setattr(planner, 'urlopen', fake_provider)
    assert client.get('/api/plans').json['data']['ai_available']
    assert client.post('/api/plans/compare', json=plan()).json['data']['comparison']['feedback_mode'] == 'local'
    assert not sent
    valid = client.post('/api/plans/compare', json=plan(use_ai=True)).json['data']['comparison']
    assert valid['feedback_mode'] == 'ai'
    assert valid['feedback'][0]['excerpt'] == 'new collection'
    request_content = json.loads(sent[0]['input'])
    assert request_content['draft'] == plan()['draft']
    assert 'median' in request_content['scenarios'][0]['evidence']
    assert client.post('/api/plans/compare', json=plan(use_ai=True)).json['data']['comparison']['feedback_mode'] == 'fallback'


def test_caption_evaluation_separates_time_and_pages(tmp_path):
    csv = tmp_path / 'new_posts.csv'
    rows = ['post_id,page_id,published_at,post_type,caption,page_likes,paid,total_interactions']
    for page in ('a', 'b', 'c'):
        for month, interactions in ((1, 100), (2, 150), (3, 210), (4, 250)):
            rows.append(f'{month},{page},2026-{month:02d}-01T12:00:00Z,photo,See the summer collection,1000,0,{interactions}')
    csv.write_text('\n'.join(rows), encoding='utf-8')
    result = evaluate(read_posts(csv), '2026-03-01', ['c'])
    assert result['training_posts'] == 4
    assert result['training_pages'] == 2
    assert result['excluded_posts'] == 2
    assert result['cohorts']['later_seen_pages']['posts'] == 4
    unseen = result['cohorts']['later_held_out_pages']
    assert unseen['posts'] == 2 and unseen['pages'] == 1
    assert unseen['mae']['median'] == 105
    assert set(unseen['by_format']['photo']['mae']) == {'median', 'metadata_ridge', 'caption_ridge'}
    json.dumps(result)
