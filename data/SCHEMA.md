# Data schema

The page (`index.html` + `assets/app.js`) reads two files with `fetch(...?t=Date.now())`:
`data/odds.json` and `data/news.json`. A refresh changes **only** these two files (plus `data/raw/`).

Ground rules

- **Never invent a number.** If a line, price, prop or book is not in a fetched source, write `null`
  (or leave the list empty). The page shows a grey "Not available".
- American odds are **integers** (`-110`, `150`), never strings, never floats. Lines are numbers (`-4.5`).
- Every optional field may be `null` or missing. Required fields are marked **(req)**.
- Once a game is `in_progress` or `final`, its spread/moneyline/total carry `"book": "DraftKings (closing line)"` (pre-game closing numbers, never live prices). For `in_progress` games `books`, `first_half`, `team_totals` and `props` are null because the feeds show in-game numbers.
- Run `python3 tools/validate.py` after every change. It must exit 0 before publishing.

## data/odds.json

```jsonc
{
  "meta": {
    "updated_at": "2026-12-08T18:01:44-08:00",       // (req) ISO with Pacific offset
    "updated_at_pt": "Tuesday, December 8, 2026 at 6:01 PM PT", // (req) shown at top of page
    "season": 2026,                                    // (req) int
    "week": 14,
    "week_label": "Week 14",                           // (req)
    "week_start": "2026-12-10", "week_end": "2026-12-14", // (req) YYYY-MM-DD
    "primary_book": "DraftKings",                      // book used for the main card lines
    "byes": ["Dallas Cowboys", "Arizona Cardinals"],
    "sources": [ { "name": "...", "url": "https://...", "what": "what we took from it" } ], // (req, >=1)
    "pulled_at": { "action_network": "ISO", "...": "ISO" }  // when each raw feed was pulled
  },
  "games": [                                           // (req) about 15 (validator allows 10-18)
    {
      "id": "min-ne",                                  // (req) unique, "<away>-<home>" lower case
      "espn_id": "401873109",
      "slot": "thu",                                   // thu | sun_early | sun_late | mon (also fri, sat) -> filter buttons
      "away": { "abbr": "MIN", "name": "Minnesota Vikings", "short": "Vikings",
                "color": "#4f2683", "alt_color": "#ffc62f", "record": "9-3" },  // abbr, name, color (req)
      "home": { ...same shape... },                    // (req)
      "kickoff_iso": "2026-12-10T17:15-08:00",         // (req) ISO with offset; page shows it in Pacific time
      "kickoff_pt": "Thu Dec 10, 5:15 PM PT",          // convenience text (page formats kickoff_iso itself)
      "venue": "Gillette Stadium", "city": "Foxborough, MA",
      "indoor": false,                                 // true | false | null
      "tv": "Prime Video",                             // or null
      "weather": { "summary": "Outdoors. About 40°F, ...", "temp_f": 40, "wind_mph": 5,
                   "gust_mph": 11, "precip_pct": 8, "source": "Open-Meteo forecast" },  // or null
      "status": "scheduled",                           // (req) scheduled | in_progress | final
      "final": null,                                   // { "away": 24, "home": 17 } when status is final
      "espn_url": "https://www.espn.com/nfl/game/_/gameId/401873109",
      "markets": {                                     // (req) object; each market inside may be null
        "spread":    { "away": { "line": -4.5, "odds": -119 }, "home": { "line": 4.5, "odds": -101 }, "book": "DraftKings" },
        "moneyline": { "away": -226, "home": 188, "book": "DraftKings" },
        "total":     { "line": 39.5, "over": -107, "under": -112, "book": "DraftKings" },
        "first_half": {                                // or null; each inner market may be null
          "spread": { ...same as spread... }, "moneyline": { ... }, "total": { ... }
        },
        "team_totals": { "away": { "line": 22.5, "over": -115, "under": -115 },
                         "home": { "line": 16.5, "over": -125, "under": 100 }, "book": "DraftKings" },  // or null
        "props": [                                     // or null / []
          { "type": "pass_yds", "label": "Passing yards", "player": "Kirk Cousins", "pos": "QB",
            "team": "MIN", "line": 233.5, "over": -113, "under": -111, "book": "DraftKings" },
          { "type": "anytime_td", "label": "Anytime touchdown", "player": "Aaron Jones", "pos": "RB",
            "team": "MIN", "line": null, "odds": 150, "book": "DraftKings" }
        ]                                              // types: pass_yds | rush_yds | rec_yds | anytime_td
      },
      "books": [                                       // sportsbook comparison rows, or null
        { "book": "FanDuel", "spread": { ...spread shape, no "book"... },
          "moneyline": { "away": -235, "home": 194 }, "total": { "line": 39.5, "over": -110, "under": -110 } }
      ],                                               // the page works out and highlights the best price itself
      "line_open": { "spread": { ... }, "moneyline": { ... }, "total": { ... }, "source": "..." },  // or null
      "public_betting": {                              // or null; percentages are ints 0-100
        "spread":    { "away_tickets": 55, "away_money": 64, "home_tickets": 45, "home_money": 36 },
        "moneyline": { "away_tickets": 0, "away_money": 0, "home_tickets": 0, "home_money": 0 },
        "total":     { "over_tickets": 80, "over_money": 79, "under_tickets": 20, "under_money": 21 },
        "sample_bets": 6189, "source": "Action Network tracked bets"
      },
      "predictor": { "away_pct": 69.4, "home_pct": 30.3, "source": "ESPN Matchup Predictor" }  // or null
    }
  ],
  "parlays": [                                         // the page computes combined odds and payouts from leg odds
    { "id": "safer",                                   // (req) safer | medium | longshot control the card color
      "label": "Safer", "title": "...", "why": "...", "risk": "...",   // label (req)
      "legs": [                                        // (req) at least 2
        { "game_id": "ten-det",                        // (req) must match a games[].id
          "pick": "Lions to win (moneyline)",          // (req) text shown
          "odds": -422,                                // (req) int, copied from the board
          "market": "moneyline", "side": "home", "line": null, "book": "DraftKings", "model_win_pct": 85.9 }
      ] }
  ],
  "teasers": [                                         // the page adds `points` to each leg line
    { "id": "teaser-favs", "label": "Favorites teaser", "points": 6,
      "legs": [ { "game_id": "ten-det", "side": "home", "team": "Lions", "line": -7.5, "book": "DraftKings" } ],
      "price": null,                                   // int American odds only if a source gives it
      "price_note": "Price varies by book", "why": "..." }
  ]
}
```

## data/news.json

```jsonc
{
  "updated_at": "2026-12-08T18:01:44-08:00",
  "items": [                                           // newest first (the page re-sorts anyway)
    { "id": "n057",                                    // (req) unique
      "game_id": "min-ne",                             // (req) a games[].id, or "league"
      "type": "QB status",                             // (req) Injury | Weather | QB status | Line move | Public vs sharp money | Other
      "published_at": "2026-12-07T08:40-08:00",        // (req) ISO with offset
      "headline": "...",                               // (req)
      "summary": "1-2 plain-English sentences on why it matters for the bet.",  // (req)
      "source_name": "ESPN NFL injuries",              // (req)
      "source_url": "https://www.espn.com/nfl/injuries", // (req) http(s)
      "auto": false }                                  // true = generated from the numbers by tools/build_data.py
  ]
}
```

The top three items per game (QB status first, then Injury, Weather, Public vs sharp money, Line move)
appear in that game's "Key news" strip.

## How the files are produced

1. `python3 tools/fetch_raw.py` pulls the feeds into `data/raw/`.
2. `python3 tools/build_data.py` writes `data/odds.json` and `data/news.json`.
   - Parlay and teaser legs come from `tools/parlay_plan.json` (which game, market and side); prices are copied from the fresh lines.
   - Hand-written injury and quarterback items come from `tools/news_manual.json`; line-move, betting-split and weather items are generated from the numbers.
3. `python3 tools/validate.py` checks both files.

`bash tools/refresh.sh` runs all three.
