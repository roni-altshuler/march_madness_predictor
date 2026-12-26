"""Season match centre. Build pregame inputs without access to the current result."""
from collections import defaultdict
import csv
from datetime import date, timedelta
from functools import lru_cache
from hashlib import sha256
from itertools import groupby

import numpy as np

from .centre_data import CENTRE
from .game_records import tournament_sites
from .data import ROOT, read, dump
from .model import metrics, sigmoid
from .issue import model_hash, read_issue
from .bracket import historical_field, simulate
from .train import paired_uncertainty
from .track_record import timestamp

REPORT = CENTRE / 'evaluation.json'
FEATURES = ['Home court', 'Net efficiency', 'Schedule strength', 'Last five margin',
            'Turnover rate', 'Rebound share', 'Three-point accuracy']
SCALES = [20, 15, 20, .1, .1, .1]
MIN_GAMES = 5


def games_for(year):
    with (CENTRE / f'{int(year)}.csv').open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for key in ('home_score', 'away_score'):
            row[key] = int(row[key]) if row[key] else None
        row['neutral'] = bool(int(row['neutral']))
    return rows


class Team:
    def __init__(self):
        self.opponents = []
        self.margins = []
        self.boxes = self.margin = self.turns = self.boards = 0
        self.poss = 0.0
        self.all_boards = self.made = self.attempts = 0

    def add(self, game, side, other):
        self.opponents.append(game[other])
        margin = game[side + '_score'] - game[other + '_score']
        self.margins.append(margin)
        if not game['possessions']:
            return
        self.boxes += 1
        self.margin += margin
        self.poss += float(game['possessions'])
        self.turns += int(game[side + '_turnovers'])
        self.boards += int(game[side + '_rebounds'])
        self.all_boards += int(game['home_rebounds']) + int(game['away_rebounds'])
        self.made += int(game[side + '_threes'])
        self.attempts += int(game[side + '_attempts'])

    def net(self):
        return 100 * self.margin / self.poss if self.poss else None

    def snapshot(self, teams):
        last = self.margins[-5:]
        strength = [teams[opp].net() for opp in self.opponents if teams[opp].poss]
        return dict(games=len(self.opponents), boxes=self.boxes, wins=sum(m > 0 for m in self.margins),
                    net=self.net(), strength=sum(strength)/len(strength) if strength else None,
                    recent=sum(last)/len(last) if last else None,
                    turns=self.turns/self.poss if self.poss else None,
                    boards=self.boards/self.all_boards if self.all_boards else None,
                    three=self.made/self.attempts if self.attempts else None,
                    form=''.join('W' if m > 0 else 'L' for m in last))


def vector(home, away, neutral):
    if min(home['boxes'], away['boxes']) < MIN_GAMES:
        return None
    result = [0 if neutral else 1]
    for key, scale in zip(('net', 'strength', 'recent', 'turns', 'boards', 'three'), SCALES, strict=True):
        if home[key] is None or away[key] is None:
            return None
        result.append((home[key] - away[key]) / scale)
    return result


def replay(rows, as_of):
    """Use an extra full UTC day of separation. Freeze NCAA features before the event."""
    ordered = sorted(rows, key=lambda g: (g['utc'], g['id']))
    first = next((g['utc'][:10] for g in ordered if g['event'] == '22'), None)
    teams: defaultdict[str, Team] = defaultdict(Team)
    cursor = 0

    def cutoff(g):
        day = min(g['utc'][:10], as_of[:10])
        if g['event'] == '22':
            if first is None:
                raise ValueError('Missing NCAA tournament start date')
            day = min(first, day)
        return (date.fromisoformat(day) - timedelta(days=1)).isoformat()

    for limit, group in groupby(sorted(ordered, key=cutoff), cutoff):
        while cursor < len(ordered) and ordered[cursor]['utc'][:10] < limit:
            previous = ordered[cursor]
            cursor += 1
            if previous['home_score'] is None:
                continue
            teams[previous['home']].add(previous, 'home', 'away')
            teams[previous['away']].add(previous, 'away', 'home')
        snapshots = {}
        for g in group:
            for team in (g['home'], g['away']):
                if team not in snapshots:
                    snapshots[team] = teams[team].snapshot(teams)
            a, b = snapshots[g['home']], snapshots[g['away']]
            yield g, limit, a, b, vector(a, b, g['neutral'])


def fit(prior):
    """Fixed ridge logistic experiment. No outcome-dependent feature selection."""
    x, y = np.asarray([v for v, _ in prior]), np.asarray([y for _, y in prior])
    weights = np.zeros(len(FEATURES))
    for _ in range(40):
        p = sigmoid(x @ weights)
        gradient = x.T @ (p-y) + weights
        step = np.linalg.solve((x.T * (p*(1-p))) @ x + np.eye(len(weights)), gradient)
        weights -= step
        if np.max(np.abs(step)) < 1e-9:
            break
    return weights.tolist()


def estimate(weights, x):
    return float(sigmoid(np.dot(weights, x))) if weights and x else None


def score(rows):
    if not rows:
        return None
    result = metrics(rows)
    return {key: result[key] for key in ('n', 'brier', 'log_loss', 'ece')} | {
        'correct': sum(int((r['p'] >= .5) == r['y']) for r in rows)}


def tournament_audit(year, rows, archive, snapshots, features, saved):
    season = archive[str(year)]
    model = snapshots[str(year)]['seed']
    if max(model['train_seasons']) >= year or model.get('calibration_through', 0) >= year:
        raise ValueError('Non-prior tournament model')
    path = simulate(historical_field(season), model)['recommended']['rounds']
    picks = {f"{year}-r{r}-{i}": g['winner'] for r, group in enumerate(path, 1)
             for i, g in enumerate(group['games'])}
    paired, bracket = [], 0
    for g in season['games']:
        if g['status'] != 'played':
            continue
        row, p = rows[g['schedule_game_id']]
        a, b = [features[str(year)][g[s]]['espn_id'] for s in ('a', 'b')]
        if row['event'] != '22' or {a, b} != {row['home'], row['away']} or p is None:
            raise ValueError(f"Unpaired NCAA game {g['id']}")
        home_a = row['home'] == a
        y = int(g['winner'] == g['a'])
        baseline = saved[g['id']]
        if (y != baseline['y'] or baseline['train_through'] >= year or
                (row['home_score'] > row['away_score']) != (bool(y) == home_a)):
            raise ValueError(f"Outcome or training mismatch for {g['id']}")
        paired.append(dict(game_id=g['id'], season=year, y=y, p=p if home_a else 1-p))
        bracket += int(picks[g['id']] == g['winner'])
    return paired, bracket


def build_report():
    manifest = read(CENTRE / 'sources.json')
    archive, snapshots, features, forecasts, evaluation = [
        read(ROOT / path) for path in ('data/derived/archive.json', 'artifacts/historical_models.json',
                                      'data/derived/team_features.json', 'artifacts/predictions.json',
                                      'artifacts/evaluation.json')]
    first, last = evaluation['holdout']
    saved = {g['game_id']: g for g in forecasts['seed'] if first <= g['season'] <= last}
    prior: list[tuple[list[float], int]] = []
    train_years: list[int] = []
    seasons, paired, bracket = {}, [], 0
    for year in sorted(map(int, manifest['seasons'])):
        rows = games_for(year)
        weights = fit(prior) if prior else None
        predictions, training, by_id = [], [], {}
        for game, limit, home, away, x in replay(rows, manifest['retrieved_utc']):
            p = estimate(weights, x)
            by_id[game['id']] = game, p
            if x and game['home_score'] is not None:
                y = int(game['home_score'] > game['away_score'])
                training.append((x, y))
                if p is not None:
                    predictions.append(dict(y=y, p=p))
        if len(by_id) != len(rows):
            raise ValueError('Duplicate game IDs')
        scheduled = sum(g['home_score'] is None for g in rows)
        season = dict(weights=weights, train_years=list(train_years), n_train=len(prior),
                      sha256=sha256((CENTRE / f'{year}.csv').read_bytes()).hexdigest(),
                      finals=len(rows)-scheduled, scheduled=scheduled,
                      boxes=sum(bool(g['possessions']) for g in rows), replay=score(predictions),
                      projections=sum(g['home_score'] is None and p is not None for g, p in by_id.values()))
        if first <= year <= last:
            subset, hits = tournament_audit(year, by_id, archive, snapshots, features, saved)
            season['ncaa'] = dict(form=score(subset), seed=score([saved[r['game_id']] for r in subset]),
                                  bracket_correct=hits)
            paired.extend(subset)
            bracket += hits
        seasons[str(year)] = season
        if training:
            prior.extend(training)
            train_years.append(year)
    if len(paired) != len(saved) or {r['game_id'] for r in paired} != saved.keys():
        raise ValueError('Tournament comparison must use every baseline ID exactly once')
    uncertainty = paired_uncertainty(dict(centre=paired, seed=list(saved.values())), 'centre')
    return dict(features=FEATURES, as_of=manifest['retrieved_utc'], seasons=seasons,
                holdout=evaluation['holdout'], ncaa=dict(seed=score(list(saved.values())), form=score(paired),
                bracket_correct=bracket, uncertainty=uncertainty))


def centre_summary():
    report = read(REPORT)
    return dict(years=sorted(map(int, report['seasons']), reverse=True), as_of=report['as_of'],
                holdout=report['holdout'], ncaa=report['ncaa'])


def event_label(g):
    if g['event'] == '22':
        return 'NCAA tournament'
    if g['event'] == '21':
        return 'NIT'
    if g['event'] == '161' and g['headline'].startswith('College Basketball Crown'):
        return 'College Basketball Crown'
    headline = g['headline'].split(' - ')[0].strip()
    if g['event']:
        return headline or f"Event {g['event']}"
    if any(word in headline.lower() for word in ('tournament', 'championship', 'invitational',
                                                  'classic', 'challenge', 'festival', 'tip-off', 'showcase')):
        return headline
    return g['conference'] or 'Other games'


def compact(snapshot):
    return {key: round(val, 5) if isinstance(val, float) else val for key, val in snapshot.items()}


def _snapshot(year):
    report = read(REPORT)
    key = str(int(year))
    if key not in report['seasons']:
        raise ValueError('No schedule snapshot for this season.')
    model = report['seasons'][key]
    if any(y >= int(year) for y in model['train_years']):
        raise ValueError('Non-prior match centre training season')
    if sha256((CENTRE / f'{key}.csv').read_bytes()).hexdigest() != model['sha256']:
        raise ValueError('Games changed since evaluation.')
    return report, model


def issue_candidates(year):
    """Offline input for the exclusive issue writer, never a public response."""
    report, model = _snapshot(year)
    games = []
    for game, _, _, _, x in replay(games_for(year), report['as_of']):
        if game['home_score'] is None and game['away_score'] is None:
            games.append(dict(game, p=estimate(model['weights'], x)))
    return dict(season=int(year), as_of=report['as_of'], model=model, games=games)


@lru_cache(maxsize=2)
def season_centre(year):
    report, model = _snapshot(year)
    key = str(int(year))
    digest = model_hash(model)
    path = CENTRE / 'issues' / f'{key}-{digest}.json'
    ledger = read_issue(path) if path.exists() else None
    issued_ids = ledger['games'] if ledger is not None else {}
    identities = read(ROOT / 'data/derived/team_features.json').get(key, {})
    archive = read(ROOT / 'data/derived/archive.json').get(key, {})
    mapped = {g['schedule_game_id']: g for g in archive.get('games', []) if g.get('schedule_game_id')}
    saved = {r['game_id']: r['p'] for r in read(ROOT / 'artifacts/predictions.json')['seed']
             if r['season'] == int(year)}
    teams, games = {}, []
    for g, cutoff, home, away, x in replay(games_for(year), report['as_of']):
        for side in ('home', 'away'):
            teams[g[side]] = g[side + '_name']
        row = {k: g[k] for k in ('id', 'utc', 'home', 'away', 'neutral', 'conference',
                                'headline', 'home_score', 'away_score')}
        competition = event_label(g)
        # Replay finals and cross-check existing issues only. Never fill a gap.
        replayable = g['home_score'] is not None or g['id'] in issued_ids
        row.update(competition=competition, tournament=competition not in (g['conference'], 'Other games'),
                   before=cutoff,
                   stats=[compact(home), compact(away)], p=estimate(model['weights'], x) if replayable else None)
        if row['p'] is not None:
            row['impact'] = [round(w * v, 5) for w, v in zip(model['weights'], x, strict=True)]
        match = mapped.get(g['id'])
        if match and match['id'] in saved:
            prob = saved[match['id']]
            a, b = (identities[match[side]]['espn_id'] for side in ('a', 'b'))
            if {a, b} != {row['home'], row['away']} or g['event'] != '22':
                raise ValueError('Archive matchup identity changed')
            home_a = a == row['home']
            row.update(archive=match['id'], seed_p=prob if home_a else 1-prob,
                       seeds=[match['seed_a'], match['seed_b']][::1 if home_a else -1])
        games.append(row)
    games.sort(key=lambda row: (row['utc'], row['id']))
    data = dict(season=int(year), as_of=report['as_of'], model=model, features=report['features'],
                teams=teams, games=games, sources=read(CENTRE / 'sources.json')['seasons'][key])
    if ledger is not None:
        attach_issue(data, ledger, digest)
    model['projections'] = sum('issued_at' in game for game in games)
    try:
        if sites := tournament_sites(data):
            data['game_records'] = sites
    except (OSError, ValueError):
        # An unavailable supplement must not hide a verified season or its estimates.
        data['game_record_error'] = True
    return data


def attach_issue(data, ledger, digest):
    issued = timestamp(ledger.get('issued_at'))
    if (not issued or issued < timestamp(data['as_of']) or ledger.get('season') != data['season']
            or ledger.get('as_of') != data['as_of'] or ledger.get('model') != 'centre-v1'
            or ledger.get('snapshot_hash') != digest or ledger.get('published_at', '') is not None):
        raise ValueError('Invalid estimate issue metadata')
    matched = 0
    for game in data['games']:
        if game['id'] not in ledger['games']:
            continue
        entry = ledger['games'][game['id']]
        if not isinstance(entry, list) or len(entry) != 4:
            raise ValueError('Invalid estimate issue entry')
        utc, home, away, p = entry
        if (type(p) not in (int, float) or not 0 < p < 1
                or game['home_score'] is not None or game['away_score'] is not None or game['p'] is None
                or [game[k] for k in ('utc', 'home', 'away')] != [utc, home, away]
                or timestamp(utc) <= issued or not abs(game['p'] - p) < 1e-12):
            raise ValueError('Estimate issue does not match the fixture')
        # Reproduction has a floating-point tolerance. Display the exact saved value.
        game.update(p=p, issued_at=ledger['issued_at'])
        matched += 1
    if matched != len(ledger['games']):
        raise ValueError('Unknown game in estimate issue')


if __name__ == '__main__':
    report = build_report()
    dump(REPORT, report)
    print(report['ncaa'])
