# NFL Odds Board: build report

Built Tuesday, December 8, 2026 (evening, Pacific). Data on the site was pulled at **6:01 PM PT**.

- Live site: https://reclypso.github.io/nfl-odds/
- Repo: https://github.com/Reclypso/nfl-odds (branch `main`)

## What is on the site

- **Top bar**: "Last updated" time in Pacific, then a simple four-link menu (Games, Parlays, What's Moving the Odds, How Bets Work).
- **Games**: all 15 Week 14 games (Thu Dec 10 to Mon Dec 14; Dallas and Arizona on bye). Big filter buttons: All / Thursday night (1) / Sunday early (9) / Sunday late (4, includes the Sunday night game) / Monday night (1).
  - Each card: kickoff in Pacific, TV, stadium, indoor/outdoor weather note, team logos (ESPN CDN, falling back to a colored badge), spread, moneyline ("To win") and total with prices, and a "Key news" strip.
  - "Show more bets and best prices" opens: sportsbook comparison with the best price starred, first-half lines, team totals, player props, open vs now, public betting bars, and ESPN's win projection.
  - Tapping any price adds it to the parlay calculator; a gold bar at the bottom shows the running parlay.
- **Parlays**: Safer (Lions + Seahawks to win, -163), Medium (Buccaneers +2.5, Broncos -3, Colts +2.5, +625), Longshot (Buccaneers, Colts, Chargers to win, +1006). Combined odds and $10 / $100 payouts are computed in the browser from the leg prices. Plus a calculator (board picks or typed odds, any stake) and two 6-point teasers (Lions -1.5 / Seahawks -1; Buccaneers +8.5 / Colts +8.5) with adjusted lines computed in the browser.
- **What's Moving the Odds**: 57 dated items, filterable by type and by game: 18 Injury, 11 QB status, 14 Line move, 7 Public vs sharp money, 5 Weather, 2 Other.
- **How Bets Work**, **Sources**, and the required footer.

## Markets: available vs "Not available"

| Market | Result |
|---|---|
| Spread, moneyline, total (with prices) | All 15 games, DraftKings |
| Sportsbook comparison | All 15 games, 7 books: DraftKings, FanDuel, BetMGM, Caesars, bet365, BetRivers, Fanatics. No gaps. |
| First-half spread, moneyline, total | All 15 games (DraftKings) |
| Team totals | All 15 games (DraftKings) |
| Opening line (spread, moneyline, total) | All 15 games |
| Public betting (bets % and money %) | All 15 games |
| Weather | All 15 (13 outdoor forecasts, 2 indoor) |
| Passing-yards props | 11 games have both quarterbacks. One side missing in Bears-Dolphins (no Dolphins QB), Texans-Commanders (no Commanders QB), Colts-Eagles (no Eagles QB), Giants-Seahawks (no Giants QB). |
| Rushing-yards props | 13 games both teams. Giants side missing; Steelers-Jaguars shows "Not available". |
| Receiving-yards props | 13 games both teams. Giants side and Jaguars side missing. |
| Anytime touchdown | All 15 games, two players per team |
| Teaser prices | Not available from any feed, so the page says "Price varies by book". |

Missing props are mostly games where the starting quarterback or running back is not settled, so the book has not posted them yet.

## Sources used

- **ESPN** scoreboard, game summary and odds feeds: schedule, TV, stadiums, records, Matchup Predictor, DraftKings cross-check.
- **Action Network** scoreboard feed (`/web/v2/scoreboard/nfl?bookIds=...&periods=event,firsthalf`): all seven books, first-half lines, team totals, opening lines, bet and money percentages.
- **Action Network** props feed (`/web/v2/scoreboard/nfl/markets?customPickTypes=...`): player props with prices. This was the only working source of prop prices.
- **ESPN injuries feed**: injury statuses and dates.
- **Open-Meteo**: kickoff-hour forecasts for outdoor stadiums.

Raw copies are in `data/raw/` (3.2 MB total, each file under 2 MB).

Tried and not usable: ESPN's prop feed (lines only, no prices, 4.5 MB, so dropped); the ESPN scoreboard with a date range (returns an error, so it is pulled one day at a time); several other Action Network prop URLs (404).

## Caveats

- **Sportsbook prices are the New Jersey versions** of each book as shown by Action Network. Prices in Washington or elsewhere can differ slightly.
- **The main DraftKings lines come from Action Network's feed.** I compared them with ESPN's DraftKings feed: all 15 games matched except a one-point moneyline difference on Vikings-Patriots (-225 vs -226), which is a timing difference.
- **Opening lines have no date.** Many are old look-ahead numbers (for example Patriots -4.5 before the Maye injury), so the "line move" items say so and should not be read as this week's sharp money.
- **Public betting is Action Network's own sample** (roughly 2,000 to 6,000 tracked bets a game), not the whole market.
- **News items**: the 26 line-move, betting-split and weather items are generated from the numbers. The 31 injury and quarterback items were written by hand from ESPN's injury feed as of Tuesday evening. Statements like "priced as the starter" mean the book has a passing prop posted for that player; they are not official depth-chart announcements. Official practice reports start Wednesday.
- **Parlays are research ideas** carried over from the Dec 8 picks report and re-priced on the fresh lines. None of the legs moved off their numbers between 5:37 PM and 6:01 PM.
- **Weather is 2 to 6 days out** and will change.
- The date ESPN says each injury was updated is used as the item's time; it is not always when the news first broke.

## Checks done

- `python3 tools/validate.py`: passes (15 games, 3 parlays, 57 news items). Also confirmed it fails on a bad odds value and a bad game reference.
- Screenshots at 1440 px and 390 px in `screenshots/`: no horizontal scrolling, no JavaScript console errors, with a card expanded and picks added.

## Notes for refresh runs

- `bash tools/refresh.sh` re-pulls everything, rebuilds both JSON files and validates. It is week-specific: dates, week number and stadium coordinates are at the top of `tools/fetch_raw.py`; week fields are in `tools/build_data.py`; legs are in `tools/parlay_plan.json`; hand-written news is in `tools/news_manual.json`.
- The repo-root `refresh.sh` and `REFRESH_PROMPT.md` appeared during the build. They are not mine, so I left them untouched and kept them out of the public repo via `.gitignore` (along with their run logs). Remove those lines from `.gitignore` if you want them committed.
