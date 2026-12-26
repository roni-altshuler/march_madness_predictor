"""Independent checks on saved estimates, outcomes, chronology and event joins."""
from datetime import timedelta
from hashlib import sha256
import math
from shutil import copyfile

import pytest

from madness import centre
from madness.centre import (REPORT, attach_issue, build_report, centre_summary, games_for,
                            issue_candidates, replay, season_centre, vector)
from madness.centre_data import CENTRE, box_stats, compact_rows
from madness.data import ROOT, dump, read
from madness.issue import model_hash, pending
from madness.server import prepare_centre_reader
from madness.track_record import timestamp


def test_reproduces_frozen_evaluation_and_chronological_fit():
    saved = read(REPORT)
    actual = build_report()
    assert actual['holdout'] == [2021, 2026]
    assert actual['ncaa']['bracket_correct'] == 239
    for model, correct in [('seed', 269), ('form', 255)]:
        assert actual['ncaa'][model]['n'] == 377
        assert actual['ncaa'][model]['correct'] == correct
        assert actual['ncaa'][model] == pytest.approx(saved['ncaa'][model], abs=1e-11)
    assert actual['ncaa']['uncertainty']['interval95'] == pytest.approx(
        saved['ncaa']['uncertainty']['interval95'], abs=1e-11)
    assert actual['ncaa']['form']['brier'] > actual['ncaa']['seed']['brier']
    assert sum(s['scheduled'] + s['finals'] for s in saved['seasons'].values()) == 43246
    assert sum(s['bracket_correct'] for s in (m['ncaa'] for m in saved['seasons'].values() if 'ncaa' in m)) == 239
    for key, model in actual['seasons'].items():
        expected = saved['seasons'][key]
        assert all(y < int(key) for y in model['train_years'])
        assert model['sha256'] == expected['sha256'] == sha256((CENTRE / f'{key}.csv').read_bytes()).hexdigest()
        assert model['n_train'] == expected['n_train']
        if model['weights']:
            assert model['weights'] == pytest.approx(expected['weights'], abs=1e-10)
            assert model['replay'] == pytest.approx(expected['replay'], abs=1e-11)
        else:
            assert key == '2019'
    assert read(ROOT / 'artifacts/models.json')['primary'] == 'seed'


def test_prior_results_only_even_if_sorted_backwards_or_tournament_labels_change():
    rows = games_for(2026)
    limit = centre_summary()['as_of']

    def tournament(rows):
        return {g['id']: (date, a, b, x) for g, date, a, b, x in replay(rows, limit) if g['event'] == '22'}

    expected = tournament(rows)
    assert {v[0] for v in expected.values()} == {'2026-03-16'}
    assert len(expected) == 67
    for g in rows:
        if g['utc'][:10] >= '2026-03-16':
            g.update(home_score=g['away_score'], away_score=g['home_score'], home_turnovers='70')
    assert tournament(rows[::-1]) == expected
    # Strictly pre-cutoff box counts for both participants, independently recomputed.
    for g in rows:
        if g['event'] == '22':
            for side, stats in zip(('home', 'away'), expected[g['id']][1:3]):
                past = [r for r in rows if r['utc'][:10] < '2026-03-16' and g[side] in (r['home'], r['away'])]
                assert stats['games'] == len(past)
                assert stats['boxes'] == sum(bool(r['possessions']) for r in past)


def test_ncaa_and_nit_are_exact_provider_events_in_each_snapshot():
    for year in centre_summary()['years']:
        rows = games_for(year)
        for code, name in [('21', 'NIT'), ('22', 'NCAA tournament')]:
            ids = {row['id'] for row in rows if row['event'] == code}
            assert {row['id'] for row in rows if centre.event_label(row) == name} == ids
            if year == 2027:
                assert not ids


def test_first_four_separate_and_seed_probabilities_oriented_by_id():
    data = season_centre(2026)
    seed = {r['game_id']: r['p'] for r in read(ROOT / 'artifacts/predictions.json')['seed']}
    archive = {g['id']: g for g in read(ROOT / 'data/derived/archive.json')['2026']['games']}
    identities = read(ROOT / 'data/derived/team_features.json')['2026']
    ncaa = [r for r in data['games'] if r['competition'] == 'NCAA tournament']
    assert sum(g['competition'] == 'College Basketball Crown' for g in data['games']) == 7
    assert sum(g['competition'] == 'NIT' for g in data['games']) == 31
    assert sum(g['competition'] == 'Big Ten Conference' for g in data['games']) == 180
    assert sum(g['competition'] == 'Big Ten Tournament' for g in data['games']) == 17
    assert {r['archive'] for r in ncaa if 'archive' in r} == set(archive)
    assert len(ncaa) == 67
    for g in ncaa:
        if 'First Four' in g['headline']:
            assert 'archive' not in g and 'seed_p' not in g
            continue
        match = archive[g['archive']]
        home_a = identities[match['a']]['espn_id'] == g['home']
        assert g['seed_p'] == pytest.approx(seed[match['id']] if home_a else 1-seed[match['id']])
        assert g['seeds'][0] == match['seed_a' if home_a else 'seed_b']
        assert g['p'] == pytest.approx(1 / (1 + math.exp(-sum(g['impact']))), abs=1e-5)
        a, b = g['stats']
        assert vector(a, b, True) == pytest.approx([-v for v in vector(b, a, True)])
        assert vector(dict(a, boxes=4), b, False) is None
        assert vector(dict(a, three=None), b, False) is None


def test_upcoming_is_a_dated_snapshot_and_does_not_create_tournament_entrants():
    data = season_centre(2027)
    assert data['model']['n_train'] == 30730
    assert len(data['games']) == 5262
    scheduled = [g for g in data['games'] if g['home_score'] is None]
    assert len(scheduled) == 3112
    for g in scheduled:
        assert g['away_score'] is None and g['competition'] != 'NCAA tournament'
        assert g['before'] == '2026-12-22'
        assert 0 < g['p'] < 1 and 'seed_p' not in g
        assert timestamp(data['as_of']) <= timestamp(g['issued_at']) < timestamp(g['utc'])
    assert all('issued_at' not in g for g in data['games'] if g['home_score'] is not None)
    assert read(ROOT / 'data/field_2027.json')['slots'] == []
    assert pending(data, timestamp(scheduled[-1]['utc'])) == {}
    assert scheduled[0]['id'] not in pending(data, timestamp(scheduled[0]['utc']))
    with pytest.raises(ValueError):
        pending(data, timestamp(data['as_of']) - timedelta(seconds=1))


@pytest.fixture
def isolated_issues(tmp_path, monkeypatch):
    """Keep the original issue immutable and isolate the public season cache."""
    for name in ('2026.csv', '2027.csv', 'sources.json'):
        copyfile(CENTRE / name, tmp_path / name)
    source = CENTRE / 'issues' / f"2027-{model_hash(read(REPORT)['seasons']['2027'])}.json"
    monkeypatch.setattr(centre, 'CENTRE', tmp_path)
    season_centre.cache_clear()
    yield tmp_path / 'issues' / source.name, read(source)
    season_centre.cache_clear()


def test_missing_issue_withholds_odds_but_preserves_offline_generation(isolated_issues, monkeypatch):
    path, ledger = isolated_issues
    candidates = issue_candidates(2027)
    assert pending(candidates, timestamp(ledger['issued_at'])).keys() == ledger['games'].keys()
    for row in candidates['games']:
        assert row['p'] == pytest.approx(ledger['games'][row['id']][3], abs=1e-12)
    calls = []
    original = centre.estimate

    def track(weights, x):
        calls.append(1)
        return original(weights, x)

    monkeypatch.setattr(centre, 'estimate', track)
    data = season_centre(2027)
    assert not path.exists()
    assert len(calls) == data['model']['finals']
    assert data['model']['projections'] == 0
    assert any(g['home_score'] is not None and g['p'] is not None for g in data['games'])
    scheduled = [g for g in data['games'] if g['home_score'] is None]
    assert len(scheduled) == 3112
    assert all(g['p'] is None and 'issued_at' not in g and 'impact' not in g for g in scheduled)


def test_partial_issue_uses_exact_saved_values_even_after_cache_eviction(isolated_issues, monkeypatch):
    path, ledger = isolated_issues
    missing = next(iter(ledger['games']))
    del ledger['games'][missing]
    dump(path, ledger)
    original = centre.estimate

    def different_rounding(weights, x):
        value = original(weights, x)
        return math.nextafter(value, 0) if value is not None else None

    monkeypatch.setattr(centre, 'estimate', different_rounding)
    lookup = prepare_centre_reader()
    season_centre.cache_clear()
    monkeypatch.setattr(centre, 'estimate', lambda *_: pytest.fail('Request triggered estimation'))
    data = lookup(2027)
    assert data['model']['projections'] == 3111
    scheduled = {g['id']: g for g in data['games'] if g['home_score'] is None}
    assert scheduled[missing]['p'] is None
    assert 'issued_at' not in scheduled[missing] and 'impact' not in scheduled[missing]
    for key, entry in ledger['games'].items():
        assert scheduled[key]['p'] == entry[3]
        assert scheduled[key]['issued_at'] == ledger['issued_at']


def test_invalid_issue_blocks_season_preparation(isolated_issues):
    path, ledger = isolated_issues
    next(iter(ledger['games'].values()))[3] = None
    dump(path, ledger)
    lookup = prepare_centre_reader()
    assert lookup(2026)['model']['finals'] == 5752
    with pytest.raises(ValueError, match='does not match'):
        lookup(2027)
    with pytest.raises(ValueError, match='does not match'):
        season_centre(2027)


def test_duplicate_issue_id_cannot_silently_replace_an_estimate(isolated_issues):
    path, ledger = isolated_issues
    dump(path, ledger)
    key = next(iter(ledger['games']))
    raw = path.read_text(encoding='utf-8')
    path.write_text(raw.replace(f'"{key}":', f'"{key}": null, "{key}":', 1), encoding='utf-8')
    with pytest.raises(ValueError, match='Duplicate field or game ID'):
        season_centre(2027)


@pytest.mark.parametrize('tamper', ['date', 'team', 'score', 'prediction', 'published', 'unknown'])
def test_estimate_ledger_rejects_mismatched_games_and_publication(tamper):
    data = season_centre(2027)
    digest = model_hash(data['model'])
    ledger = read(CENTRE / 'issues' / f'2027-{digest}.json')
    g = next(dict(g) for g in data['games'] if g.get('issued_at'))
    ledger['games'] = {g['id']: ledger['games'][g['id']]}
    if tamper == 'date':
        ledger['issued_at'] = g['utc']
    if tamper == 'team':
        g['home'] = g['away']
    if tamper == 'score':
        g['home_score'] = 0
    if tamper == 'prediction':
        g['p'] = .5
    if tamper == 'published':
        ledger['published_at'] = ledger['issued_at']
    if tamper == 'unknown':
        ledger['games']['missing'] = ledger['games'][g['id']]
    with pytest.raises(ValueError):
        attach_issue(dict(data, games=[g]), ledger, digest)


def test_unsupported_and_warmup_seasons():
    assert all(g['p'] is None for g in season_centre(2019)['games'])
    for year in [2020, 2028, 1939]:
        with pytest.raises(ValueError, match='No schedule'):
            season_centre(year)


def test_ingest_rejects_duplicates_and_preserves_missing_boxes():
    assert box_stats({'id': 1, 'home_id': 2}, {}) == [None] * 9
    with pytest.raises(ValueError, match='Duplicate'):
        list(compact_rows(2026, [{'id': 1}, {'id': 1}], [], '2026-01-01'))


def test_capture_excludes_same_minute_past_uncertain_and_invalid_tips():
    fields = dict(season=2027, home_conference_id=9, away_conference_id=9, home_id=1, away_id=2,
                  home_location='A', away_location='B', neutral_site=False, groups_name=None,
                  tournament_id=None, notes_headline='', status_type_name='STATUS_SCHEDULED',
                  status_type_completed=False, time_valid=True)
    games = [dict(fields, id=i, date=t) for i, t in enumerate(
        ['2026-12-23T00:48Z', '2026-12-23T00:49Z', '2026-12-23T00:49', None, 'invalid'])]
    games.append(dict(fields, id=6, date='2026-12-23T01:00Z', time_valid=False))
    rows = list(compact_rows(2027, games, [], '2026-12-23T00:48:48+00:00'))
    assert [r[0] for r in rows] == [1]
    assert all(x is None for x in rows[0][10:])
