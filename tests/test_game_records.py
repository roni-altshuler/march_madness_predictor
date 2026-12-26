"""Retrospective Final Four records must not alter the forecast projection."""
import json
from datetime import datetime

import pytest

from madness import game_records as records
from madness.centre import season_centre
from madness.server import prepare_centre_reader


def test_verified_games_and_local_dates():
    season = season_centre(2026)
    sites = season['game_records']
    assert {k: v['local_date'] for k, v in sites.items()} == {
        '401856598': '2026-04-04', '401856599': '2026-04-04', '401856600': '2026-04-06'}
    games = [g for g in season['games'] if g['id'] in sites]
    assert [g['archive'] for g in games] == ['2026-r5-0', '2026-r5-1', '2026-r6-0']
    assert all(g['competition'] == 'NCAA tournament' and g['neutral'] for g in games)
    assert all(r['venue']['wikidata'] == 'Q867160' and 'lineups' not in r for r in sites.values())
    assert all(r['box_score'].startswith('https://') for r in sites.values())
    assert not records.tournament_sites(dict(season, season=2025))
    assert 'game_records' not in season_centre(2027)


@pytest.mark.parametrize('change', [
    {'id': '401858363'}, {'competition': 'NIT'}, {'neutral': False},
    {'archive': '2026-r5-0'}, {'utc': '2026-04-06T00:50Z'}, {'home_score': None},
    {'away_score': 69}, {'home': '41', 'away': '130'},
])
def test_no_join_on_partial_or_conflicting_identity(change):
    season = season_centre(2026)
    games = [dict(g, **change) if g['id'] == '401856600' else g for g in season['games']]
    with pytest.raises(ValueError, match='completed NCAA game'):
        records.tournament_sites(dict(season, games=games))


def test_source_integrity_and_cutoff(tmp_path, monkeypatch):
    season = season_centre(2026)
    with pytest.raises(ValueError, match='completed NCAA game'):
        records.tournament_sites(dict(season, as_of='2026-04-07T00:50Z'))
    with pytest.raises(ValueError, match='schedule changed'):
        records.tournament_sites(dict(season, model={'sha256': ''}))
    path = tmp_path / 'record.json'
    path.write_bytes(records.SITES.read_bytes() + b' ')
    monkeypatch.setattr(records, 'SITES', path)
    with pytest.raises(ValueError, match='Unverified'):
        records.tournament_sites(season)


def test_public_fields_and_local_dates_are_scoped_to_the_verified_games():
    season = prepare_centre_reader()(2026)
    sites = season['game_records']
    assert sum(g['competition'] == 'NCAA tournament' for g in season['games']) == 67
    # Indianapolis observed EDT on these dates. Keep this check independent
    # of a system time zone database, which is optional on Windows.
    local_tips = {
        '401856598': '2026-04-04T18:09-04:00',
        '401856599': '2026-04-04T21:19-04:00',
        '401856600': '2026-04-06T20:50-04:00',
    }
    for game in season['games']:
        if game['id'] not in sites:
            continue
        record = sites[game['id']]
        assert set(record) == {'venue', 'local_date', 'box_score', 'checked_utc'}
        assert set(record['venue']) == {'name', 'city', 'state', 'wikidata', 'revision', 'license'}
        local_tip = datetime.fromisoformat(local_tips[game['id']])
        assert local_tip == datetime.fromisoformat(game['utc'])
        assert local_tip.date().isoformat() == record['local_date']


def test_unavailable_records_cannot_change_estimates(tmp_path, monkeypatch):
    original = dict(season_centre(2026))
    original.pop('game_records')
    monkeypatch.setattr(records, 'SITES', tmp_path / 'absent.json')
    season_centre.cache_clear()
    try:
        fallback = dict(season_centre(2026))
        assert fallback.pop('game_record_error')
        assert json.dumps(fallback, sort_keys=True) == json.dumps(original, sort_keys=True)
    finally:
        season_centre.cache_clear()


def test_duplicate_schedule_id_rejects_the_join():
    season = season_centre(2026)
    duplicate = season['games'] + [season['games'][-1]]
    with pytest.raises(ValueError, match='completed NCAA game'):
        records.tournament_sites(dict(season, games=duplicate))
