"""Read pinned postgame facts only after the Match centre replay is complete."""
from hashlib import sha256
import json

from .data import ROOT
from .track_record import timestamp

SITES = ROOT / 'data/game_records/final_four_2026.json'
SITE_SHA = 'bc24344d7b1eb86cc87c0d9c16d52d63398974b183728afd263a94bdea7d0eab'
MATCH_FIELDS = ('archive', 'utc', 'home', 'away', 'home_score', 'away_score')


def _verified_sites():
    # Neither a stale season nor an arbitrary local file can supply content or URLs.
    with SITES.open('rb') as stream:
        raw = stream.read(8193)
    if len(raw) > 8192 or sha256(raw).hexdigest() != SITE_SHA:
        raise ValueError('Unverified Final Four records')
    return json.loads(raw)


def tournament_sites(data):
    """Keep the source check date separate from the older game and model snapshot."""
    if data['season'] != 2026:
        return {}
    source = _verified_sites()
    if (source['version'], source['season'], source['event'], source['schedule_csv_sha256']) != (
            1, data['season'], '22', data['model']['sha256']):
        raise ValueError('Final Four schedule changed')
    games = {g['id']: g for g in data['games']}
    sites: dict[str, dict] = {}
    checked, snapshot = timestamp(source['checked_utc']), timestamp(data['as_of'])
    for entry in source['games']:
        key = entry['id']
        game = games.get(key)
        tip = timestamp(entry['utc'])
        if (key in sites or len(games) != len(data['games']) or not game
                or game['competition'] != 'NCAA tournament' or not game['neutral']
                or not checked or not snapshot or not tip or tip >= min(checked, snapshot)
                or any(game.get(k) is None or game[k] != entry[k] for k in MATCH_FIELDS)):
            raise ValueError('Final Four record does not match a completed NCAA game')
        sites[key] = dict(venue=source['venue'], local_date=entry['local_date'],
                          box_score=entry['box_score'], checked_utc=source['checked_utc'])
    return sites
