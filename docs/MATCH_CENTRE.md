# Match centre

This guide describes the current source and its local static export.
The [23 December 2026 public release](https://github.com/roni-altshuler/march_madness_predictor/actions/runs/51218516895)
includes Match centre. It predates the saved-estimate checks, NIT-specific
links and explicit unavailable-season messages described here.

Open **Match centre** in the main navigation. Select the year the season ends,
then choose a conference, tournament or other event. Filter by team, date in
UTC or status. A game links to the tournament model comparison when the same
game is in the bracket archive. **Records** shows wins, losses, win percentage
and point differential for the selected finals. Official standings can differ.
**Model results** normally shows the full NCAA backtest and a separate
all-competition season summary. With NIT selected, this tab explains that
there is no separate NIT evaluation. NIT game details link to that season's
NIT records.

## Season and tournament links

Use the same fragments after the local site root or an exported project path.

| Fragment | What to expect in the saved snapshot |
|---|---|
| `#centre?year=2026&event=NIT` | 31 NIT games, 32 teams, separate from the NIT Season Tip-Off |
| `#centre?year=2026&event=NCAA+tournament` | 67 games including the First Four |
| `#centre?year=2026&event=NIT&game=401858363&inspect=1` | The recorded Auburn–Tulsa NIT final |
| `#centre?year=2027&event=NIT` | No NIT games in the snapshot |
| `#archive?year=2020` | Cancelled NCAA tournament |
| `#archive?year=2027` | Unknown field and a link to the calendar |

The year is the season end year. The NIT uses provider event 21 and the NCAA
tournament uses event 22. A game ID must belong to the selected year and
competition. With no competition specified, a known game opens its recorded
competition. A link to another competition on a main-bracket page offers
Match centre. The original selection stays in the URL on an unavailable page.
Browser Back and Forward revisit season and competition choices. The
2027 NCAA field, seeds and opening assignments await official confirmation.

## Final Four game records

This revision adds three postgame records. Open the 2026 NCAA tournament
in Match centre and select one of its first three games. The title game opens
directly at `#centre?year=2026&event=NCAA+tournament&game=401856600&inspect=1`.

| Schedule ID | Bracket game | Local date | Box score |
| --- | --- | --- | --- |
| 401856598 | 2026-r5-0 | April 4 | [UConn 71–62 Illinois](https://uconnhuskies.com/sports/mens-basketball/stats/2025/illinois/boxscore/25484) |
| 401856599 | 2026-r5-1 | April 4 | [Arizona 73–91 Michigan](https://arizonawildcats.com/sports/mens-basketball/stats/2025/michigan/boxscore/31728) |
| 401856600 | 2026-r6-0 | April 6 | [Michigan 69–63 UConn](https://uconnhuskies.com/sports/mens-basketball/stats/2025-26/michigan/boxscore/25486) |

The games took place at [Lucas Oil Stadium, Indianapolis](https://www.wikidata.org/w/index.php?title=Q867160&oldid=2544776230).
The stadium name and city use Wikidata structured facts under
[CC0](https://creativecommons.org/publicdomain/zero/1.0/). The school box scores
verify each site and local date. The schedule keeps the original SportsDataverse
UTC timestamp. Two games have a later calendar date in UTC than in Indianapolis.

The [versioned record](../data/game_records/final_four_2026.json) documents the
December 26 source check separately from the December 23 game snapshot.
The SHA-256 in `madness/game_records.py` pins the curated facts, not the mutable
school pages. The adapter checks event, season, schedule digest, game and archive
IDs, ordered teams, neutral site, UTC and final scores. It runs after estimation.
A rejected supplement leaves the underlying schedule intact.

Coverage is 3 of 67 NCAA tournament games in 2026 and 0 of 31 NIT games.
The supplement contains no roster, staffing, injury or availability data.
No information from the box scores is treated as available before tipoff.

## Coverage

The snapshot was prepared on 23 December 2026 at 00:48 UTC. It contains 43,246
games. Scheduled fixtures can change. The browser offers an upcoming filter by
tip time and preserves the captured schedule when no result is available.
The separate historical bracket archive still covers 41 tournaments.

For scheduled games, the list and detail views use the probability from the
saved issue file. A missing file or game leaves the fixture visible with
dashes. The detail view explains that no saved estimate is available and
omits the factor breakdown. **Model results** counts only saved
scheduled estimates. A past scheduled tip without a recorded score stays
**No result**. The estimate time alone cannot prove pre-tip publication.

| Season ending | Finals | Paired boxes | Scheduled at capture |
|---|---:|---:|---:|
| 2019 | 5,605 | 5,603 | — |
| 2021 | 3,947 | 3,946 | — |
| 2022 | 5,475 | 5,475 | — |
| 2023 | 5,715 | 5,714 | — |
| 2024 | 5,726 | 5,723 | — |
| 2025 | 5,764 | 5,759 | — |
| 2026 | 5,752 | 5,752 | — |
| 2027 | 2,150 | 2,149 | 3,112 |

The source is the men's college schedule. Both sides must have a conference
identifier. We retain completed non-tied finals and future scheduled games with
a valid time and two known teams. Missing times, forfeits, cancellations,
postponements and stale scheduled rows are omitted. There is no 2020 schedule
in this panel. The separate 2020 NCAA tournament was cancelled.

Event filters use the provider's NCAA and NIT tournament IDs, other tournament
headlines, recognizable event labels and conference names. Unclassified games
remain in **Other games**. Source labels can split or combine events. The
coverage is partial. These records do not establish official qualification or
tie-breaking rules. First Four games appear here as schedule games. The seed
model, main-bracket archive and historical bracket replay still exclude those
games and preliminary losers. No current tournament entrants are inferred.

[SportsDataverse hoopR-mbb-data authors](https://github.com/sportsdataverse/hoopR-mbb-data),
upstream ESPN, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
We adapted schedules and team boxes into compact game rows, estimated
possessions, team statistics and experimental forecasts. The [source
manifest](../data/centre/sources.json) records retrieval, release URLs and
SHA-256 hashes. The [evaluation](../data/centre/evaluation.json) records
derived CSV hashes, sample sizes, annual weights and results. Historical
releases can include later corrections. No contemporaneous data feed is claimed.

## What the probabilities measure

The established March Madness pick remains the seed baseline. Its training
and calibration procedures are unchanged. The team-statistics experiment
is a separate ridge logistic regression. Each annual fit uses all eligible
games in earlier covered seasons. The first season warms up the model.
The 2026–27 weights use 30,730 games ending through 2026. Each season starts
with empty team records. Current-season results update the inputs, without
refitting weights for each game. No repeated holdout tuning is performed.

For a game on UTC date D, input games must start **before** D minus one day.
We use the earlier of the scheduled date and snapshot date. For the NCAA
tournament all teams freeze together before its first game, including the First
Four. This leaves an extra UTC day between the latest included game and the
target. The schedule uses actual opponents, so later matchups are conditional
on who advanced. Results of the target game and later games do not enter the
prediction. Scheduled games have no results or box statistics. All scheduled
predictions here use games before 22 December 2026 UTC. Future dates do not
receive hypothetical updates.

* Estimated possessions average the teams' field goal attempts minus offensive
  rebounds plus turnovers plus 0.44 times free throw attempts.
* Net efficiency is points scored minus points allowed per 100 estimated
  possessions. Schedule strength is the mean prior opponent net efficiency,
  weighted by games played against each opponent. Both enter separately, so
  the model learns a schedule adjustment. This is a simple opponent adjustment.
* The other inputs are average margin over the last five games, total
  turnovers per estimated possession, share of all rebounds, made threes per
  attempt and a home-court indicator that is zero at neutral sites.
* Games with missing paired boxes count toward wins and margin only, and can
  identify opponents for schedule strength. Both teams need at least five
  paired boxes and every required ratio. Otherwise the estimate is absent.
* The model uses left minus right differences divided by 20, 15, 20, 0.1,
  0.1 and 0.1 respectively, plus home court. The fixed ridge penalty is 1.
  Summing the displayed signed contributions before rounding gives the left
  team's log odds. The logistic function converts this sum to a probability.
  The experiment has no separate calibration step, injury, lineup or market
  inputs. Model weights are associations, not causal claims.

## Evaluation

The inspected rolling 2021–2026 period compares exactly 377 played main-bracket
games by game ID and verified participant IDs. The seed baseline picked 269
winners, with Brier 0.19358 and log loss 0.56876. The new experiment picked 255,
with Brier 0.19931 and log loss 0.57976. Lower losses are better. The paired
Brier difference was +0.00573 with a 95% tournament bootstrap interval of
+0.00177 to +0.00940. Six tournaments give unstable uncertainty estimates.
The experimental model did worse. The older March 1 form challenger in
[MODEL.md](MODEL.md) is a different model.

Replaying deterministic seed picks through the whole main bracket yielded
239 correct winner slots out of 377 played slots, one point per slot. The
2021 no-contest is excluded. Ties choose the first team in bracket order.
All-competition replays use provider home order to break exact ties.
These are retrospective reconstructions. None count as published forecasts.

## Reproduce or extend

The static build and local API use bundled CSVs and annual coefficients.
During export and before the local server accepts requests, March Lab checks
saved issues against the season, model and data snapshot, participants, tip
time and replayed probability. A duplicate issue key or a mismatched entry
blocks static export and makes that season unavailable in the local API.
Other seasons remain accessible. The local server retains scheduled seasons in memory.
Export again or start a new local server to pick up a reviewed snapshot.
Neither path generates replacement estimates. Historical finals still show
retrospective replays. With the repository dependencies installed, run the
following from the repository root.

```sh
python -m madness.centre
python -m pytest -q tests/test_centre.py
python -m madness export
```

To regenerate the compact inputs first, run `python -m madness.centre_data`
with the exact pinned files in the ignored `data/raw/` or `data/raw/centre/`
cache. Missing files are fetched from the public releases. A checksum mismatch
stops ingestion. Upstream in-season assets change and can become unavailable
at the recorded hash. Keep the bundled inputs for reproduction in that case.

For a new season, add its independently reviewed schedule and team box URLs,
hashes and snapshot time to the manifest, regenerate inputs, rerun the
chronological evaluation, inspect coverage and verify the export. The selector
and export discover years from the evaluation. Preserve previous issue files
when refreshing the active season. Run `python -m madness.issue` once for the
new evaluated snapshot. This offline command computes candidates separately
from the public views, uses the actual UTC clock, skips events already at
tip, and creates a new file exclusively. Each entry in `data/centre/issues/`
records UTC tip, home ID, away ID and home probability under the provider game
ID. The header binds the issue time, data snapshot and model identity.
Publication remains unverified. Generating or exporting the file cannot add
to the published seed forecast record. There is no automatic data refresh or
public deployment in these commands.

## Release acceptance

For each release, start signed out at the portfolio listing if present and follow
its project link to GitHub. Check both About → Website and the README link on
desktop and mobile. Confirm the production URL, deployment commit or artifact
fingerprint, data snapshot and advertised behavior. Verify NCAA and NIT
separation, missing seasons and the distinction between replay and published
forecasts. A link-only correction belongs in its source. It needs no site rebuild.

### Recovering a combined Pages release

The [December 23 deployment](https://github.com/roni-altshuler/march_madness_predictor/actions/runs/51218516895)
used `444456e13d2a459c7bb7e9b5c11387bf7a933070`. The uploaded artifact has
expired. A local rebuild can demonstrate prior behavior but does not prove
that every byte matches what GitHub served.

If a deployment fails, first check whether production changed. Record the run,
commit, URLs and hashes. If only the new venue records are faulty, a reviewed
revert of the venue change restores the application at `0dec091` while
retaining the season navigation and saved-estimate checks. If the earlier
changes are implicated too, compare the affected application paths against
the December revision on a fresh branch. Restore only reviewed paths and
keep both gated workflows. Never rerun the old workflow or reset main.

Use the pinned requirements in a clean checkout, run the full verification
suite and rebuild with `python -m madness export`. Check the exported data,
static browser journeys, known-good asset hashes and the behavior being
recovered. Require review, successful hosted checks and a separate production
decision. Only then run **Publish March Lab** on the verified recovery commit
on main with `deploy_pages` explicitly enabled. Repeat the visitor and
fingerprint checks above.
