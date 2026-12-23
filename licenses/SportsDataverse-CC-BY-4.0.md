# SportsDataverse attribution and license record

Publisher: SportsDataverse hoopR-mbb-data authors. Upstream: ESPN.
Retrieved 2026-10-03 from
https://raw.githubusercontent.com/sportsdataverse/hoopR-mbb-data/main/LICENSE.md

The publisher identifies the repository's data, code and documentation as
Creative Commons Attribution 4.0 International (CC BY 4.0).
License: https://creativecommons.org/licenses/by/4.0/
Full legal text: https://creativecommons.org/licenses/by/4.0/legalcode

Schedule releases:
https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_mens_college_basketball_schedules

Changes made by March Lab: extract completed games before March 1 UTC;
derive within-season Elo, win rate and mean margin; map exact team aliases;
cross-check reconstructed NCAA main-bracket results; retain available scores
and UTC dates. No endorsement by SportsDataverse, ESPN or NCAA is implied.
Every downloaded file's URL, SHA-256 hash and measured coverage are recorded
in data/derived/schedule_coverage.json.

Match centre additions, retrieved 2026-12-23, also adapt the team's box scores
from https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_mens_college_basketball_team_boxscores
and schedules into compact event rows, estimated possessions, pregame team
statistics and experimental probabilities. These derived data use the same
attribution and CC BY 4.0 license. Source URLs and SHA-256 hashes are in
data/centre/sources.json. Scope and changes are detailed in docs/MATCH_CENTRE.md.
