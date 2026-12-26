"""Write a new local issue file. An issue is never evidence of publication."""
from datetime import datetime, timezone
from hashlib import sha256
import json

from .centre_data import CENTRE
from .track_record import timestamp


def model_hash(model):
    fields = {k: model[k] for k in ('weights', 'train_years', 'n_train', 'sha256')}
    return sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()


def read_issue(path):
    def unique_fields(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError('Duplicate field or game ID in estimate issue')
        return fields

    ledger = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_fields)
    if not isinstance(ledger, dict) or not isinstance(ledger.get('games'), dict):
        raise ValueError('Invalid estimate issue file')
    return ledger


def pending(data, now):
    if now < timestamp(data['as_of']):
        raise ValueError('Issue time cannot precede the inputs')
    return {r['id']: [r['utc'], r['home'], r['away'], r['p']] for r in data['games']
            if r['home_score'] is None and r['away_score'] is None and r['p'] is not None
            and timestamp(r['utc']) > now}


def issue(data, directory):
    now = datetime.now(timezone.utc)
    games = pending(data, now)
    if not games:
        raise ValueError('No unplayed, future estimates to issue')
    digest = model_hash(data['model'])
    path = directory / f"{data['season']}-{digest}.json"
    directory.mkdir(exist_ok=True, parents=True)
    with path.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(dict(issued_at=now.isoformat(), published_at=None, season=data['season'],
                       model='centre-v1', snapshot_hash=digest, as_of=data['as_of'], games=games),
                  f, indent=1, allow_nan=False)
        f.write('\n')
    return path


def main():
    from .centre import REPORT, issue_candidates
    from .data import read
    year = max(map(int, read(REPORT)['seasons']))
    print(issue(issue_candidates(year), CENTRE / 'issues'))


if __name__ == '__main__':
    main()
