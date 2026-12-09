# NFL Odds Board

A large-print, plain-English NFL odds page: https://reclypso.github.io/nfl-odds/

What is on it

- **Games**: every game this week with kickoff (Pacific), TV, stadium, weather, spread, moneyline and total,
  plus an expandable section with best prices across sportsbooks, first-half lines, team totals, player props,
  line movement and public betting splits.
- **Parlays**: three ideas (Safer, Medium, Longshot), a parlay calculator and two 6-point teaser options.
- **What's Moving the Odds**: dated news (injuries, quarterback status, weather, line moves, betting splits).
- **How Bets Work**: short explanations of each bet type and how to read odds.

Research only, not guarantees. 21+. If gambling is a problem, call 1-800-GAMBLER.

## How it works

Static site, no build step, no frameworks. Layout and data are separate:

| Layout (rarely changes) | Data (changes on every refresh) |
|---|---|
| `index.html`, `assets/styles.css`, `assets/app.js` | `data/odds.json`, `data/news.json` |

The page fetches the two JSON files with a cache-busting query string and renders everything in the browser.
Anything missing from the data shows as "Not available". No number is ever made up.

## Refreshing the data

```bash
bash tools/refresh.sh        # fetch feeds -> build data/*.json -> validate
git add -A data && git commit -m "Refresh odds" && git push origin main
```

- `tools/fetch_raw.py`: pulls ESPN, Action Network and Open-Meteo feeds into `data/raw/`.
- `tools/build_data.py`: builds `data/odds.json` and `data/news.json`.
- `tools/parlay_plan.json`: which legs the parlays and teasers use (prices come from the fresh lines).
- `tools/news_manual.json`: hand-written injury and quarterback news items.
- `tools/validate.py`: checks both data files; exits non-zero on any problem.
- `tools/shots.py`: renders screenshots into `screenshots/` (serve first with `python3 -m http.server 8765`).

For a new week, update the dates, week number and stadium list at the top of `tools/fetch_raw.py`,
the week fields in `tools/build_data.py`, and the game ids in the two plan files.

The JSON schema is documented in [`data/SCHEMA.md`](data/SCHEMA.md).
