"""Build compact, auditable game inputs from pinned SportsDataverse releases."""
import csv
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen

import pyarrow.parquet as pq

from .data import ROOT, read
from .track_record import timestamp

CENTRE = ROOT / 'data/centre'
SCHEDULE = """id date season home_id away_id home_location away_location home_conference_id
away_conference_id home_score away_score neutral_site status_type_name status_type_completed
groups_id groups_name tournament_id notes_headline time_valid""".split()
BOX = """game_id team_id opponent_team_id team_score field_goals_attempted
free_throws_attempted offensive_rebounds total_rebounds total_turnovers
three_point_field_goals_made three_point_field_goals_attempted""".split()
COLUMNS = ['id', 'utc', 'home', 'away', 'home_name', 'away_name', 'neutral', 'conference',
           'event', 'headline', 'home_score', 'away_score', 'possessions'] + [
               f'{side}_{field}' for side in ('home', 'away')
               for field in ('turnovers', 'rebounds', 'threes', 'attempts')]


def source_file(source):
    """A moving release cannot silently replace the evaluated snapshot."""
    name = Path(source['url']).name
    raw = ROOT / 'data/raw'
    path = raw / name if (raw / name).exists() else raw / 'centre' / name
    if path.exists():
        blob = path.read_bytes()
    else:
        with urlopen(Request(source['url'], headers={'User-Agent': 'MarchLab/1.0'}), timeout=60) as response:
            blob = response.read(10_000_001)
    if len(blob) > 10_000_000 or hashlib.sha256(blob).hexdigest() != source['sha256']:
        raise ValueError(f'{name} does not match the pinned release. Keep the existing derived games.')
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
    return path


def box_stats(game, lookup):
    stats: list[int] = []
    estimates: list[float] = []
    for side, other in [('home', 'away'), ('away', 'home')]:
        row = lookup.get((game['id'], game[side + '_id']))
        if not row:
            return [None] * 9
        if row['opponent_team_id'] != game[other + '_id'] or row['team_score'] != game[side + '_score']:
            raise ValueError(f"Box and schedule disagree for {game['id']}")
        if any(row[k] is None or row[k] < 0 for k in BOX[4:]):
            return [None] * 9
        turns = row['total_turnovers']
        poss = row['field_goals_attempted'] - row['offensive_rebounds'] + turns + .44 * row['free_throws_attempted']
        threes, attempts = row['three_point_field_goals_made'], row['three_point_field_goals_attempted']
        if poss <= 0 or threes > attempts or not row['field_goals_attempted']:
            return [None] * 9
        estimates.append(poss)
        stats.extend((turns, row['total_rebounds'], threes, attempts))
    return [round(sum(estimates) / 2, 2), *stats]


def compact_rows(year, games, box, retrieved):
    lookup = {(row['game_id'], row['team_id']): row for row in box}
    if len(lookup) != len(box) or len({g['id'] for g in games}) != len(games):
        raise ValueError('Duplicate game or team box')
    captured = timestamp(retrieved)
    if captured is None:
        raise ValueError('Missing snapshot timestamp')
    for g in sorted(games, key=lambda row: (str(row['date']), row['id'])):
        if g['season'] != year or not all(g[s + '_conference_id'] for s in ('home', 'away')):
            continue
        tip = timestamp(g['date'])
        if tip is None or not g['time_valid']:
            continue
        played = g['status_type_name'] == 'STATUS_FINAL' and g['status_type_completed']
        if played:
            scores = [g['home_score'], g['away_score']]
            if None in scores or scores[0] == scores[1] or tip >= captured:
                raise ValueError(f"Invalid final for {g['id']}")
            stats = box_stats(g, lookup)
        elif (g['status_type_name'] == 'STATUS_SCHEDULED' and not g['status_type_completed']
              and tip > captured):
            scores, stats = [None, None], [None] * 9
        else:
            continue
        if not g['home_location'] or not g['away_location'] or g['home_id'] == g['away_id']:
            raise ValueError('Missing or ambiguous participant')
        yield [g['id'], g['date'], g['home_id'], g['away_id'], g['home_location'], g['away_location'],
               int(g['neutral_site']), g['groups_name'], g['tournament_id'], g['notes_headline'], *scores, *stats]


def rebuild_inputs():
    manifest = read(CENTRE / 'sources.json')
    for year, sources in manifest['seasons'].items():
        games = pq.read_table(source_file(sources['schedule']), columns=SCHEDULE).to_pylist()
        box = pq.read_table(source_file(sources['box']), columns=BOX).to_pylist()
        rows = list(compact_rows(int(year), games, box, manifest['retrieved_utc']))
        with (CENTRE / f'{year}.csv').open('w', encoding='utf-8', newline='') as out:
            writer = csv.writer(out, lineterminator='\n')
            writer.writerow(COLUMNS)
            writer.writerows(rows)
        print(year, len(rows), 'games')


if __name__ == '__main__':
    rebuild_inputs()
