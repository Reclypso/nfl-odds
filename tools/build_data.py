#!/usr/bin/env python3
"""Turn data/raw/* (from tools/fetch_raw.py) into data/odds.json and data/news.json.

Rules:
  * Every number written here is copied from a fetched feed. Nothing is invented.
  * If a market is missing in the feeds it is written as null (the page shows "Not available").
Run from anywhere:  python3 tools/build_data.py
"""
import json, os, datetime, zoneinfo, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
RAW = os.path.join(ROOT, 'data', 'raw')
PT = zoneinfo.ZoneInfo('America/Los_Angeles')
L = lambda n: json.load(open(os.path.join(RAW, n)))

sb = L('espn_scoreboard.json'); an = L('an_scoreboard.json'); eodds = L('espn_odds.json')
summ = L('espn_summary.json'); props_raw = L('an_props.json'); wx = L('open_meteo.json'); pulled = L('pulled_at.json')

FIX = {'WAS': 'WSH', 'LA': 'LAR', 'JAC': 'JAX'}
# Sportsbooks shown in the comparison table (Action Network book id -> name). NJ feeds.
BOOKS = [(68, 'DraftKings'), (69, 'FanDuel'), (75, 'BetMGM'), (123, 'Caesars'), (79, 'bet365'), (71, 'BetRivers'), (2988, 'Fanatics')]
PRIMARY, CONSENSUS, OPEN = '68', '15', '30'
BOOKNAME = {str(i): n for i, n in BOOKS}; BOOKNAME[CONSENSUS] = 'Consensus'; BOOKNAME[OPEN] = 'Open'

def iv(x):
    """American odds -> int or None."""
    try:
        if x is None: return None
        x = int(round(float(x)))
        return x if x != 0 else None
    except Exception: return None
def fv(x):
    try: return None if x is None else float(x)
    except Exception: return None

def parse_market(ev, T, a, h):
    """ev = Action Network market dict for one book+period. Returns our spread/moneyline/total/team_totals."""
    out = {'spread': None, 'moneyline': None, 'total': None, 'team_totals': None}
    if not ev: return out
    s = {T.get(o.get('team_id')): o for o in ev.get('spread', [])}
    # a feed row caught mid-update can show two sides that do not mirror (e.g. +5.5 / -6.5); treat that spread as not available
    if a in s and h in s and fv(s[a].get('value')) is not None and fv(s[h].get('value')) is not None and abs(fv(s[a]['value']) + fv(s[h]['value'])) < 1e-9:
        out['spread'] = {'away': {'line': fv(s[a]['value']), 'odds': iv(s[a].get('odds'))},
                         'home': {'line': fv(s[h]['value']), 'odds': iv(s[h].get('odds'))}}
    m = {T.get(o.get('team_id')): o for o in ev.get('moneyline', [])}
    if a in m and h in m and iv(m[a].get('odds')) is not None and iv(m[h].get('odds')) is not None:
        out['moneyline'] = {'away': iv(m[a]['odds']), 'home': iv(m[h]['odds'])}
    t = {o.get('side'): o for o in ev.get('total', [])}
    if 'over' in t and 'under' in t and fv(t['over'].get('value')) is not None:
        out['total'] = {'line': fv(t['over']['value']), 'over': iv(t['over'].get('odds')), 'under': iv(t['under'].get('odds'))}
    tt = {}
    for o in ev.get('core_bet_type_6_team_score', []):
        if o.get('is_alt_market'): continue
        tt.setdefault(T.get(o.get('team_id')), {})[o.get('side')] = o
    if a in tt and h in tt and all('over' in tt[x] and 'under' in tt[x] for x in (a, h)):
        out['team_totals'] = {k: {'line': fv(tt[x]['over']['value']), 'over': iv(tt[x]['over'].get('odds')), 'under': iv(tt[x]['under'].get('odds'))}
                              for k, x in (('away', a), ('home', h))}
    return out

def pick(mk, period, key, T, a, h):
    """Primary book first, then consensus. Returns (value, book name) or (None, None)."""
    for b in (PRIMARY, CONSENSUS):
        v = parse_market((mk.get(b) or {}).get(period), T, a, h)[key]
        if v: return dict(v, book=BOOKNAME[b])
    return None

def slot_of(dt):
    wd = dt.strftime('%a')
    if wd == 'Thu': return 'thu'
    if wd == 'Mon': return 'mon'
    if wd == 'Sun': return 'sun_early' if dt.hour < 13 else 'sun_late'
    return wd.lower()

# ---- props lookup -------------------------------------------------------
PROP_DEFS = [('core_bet_type_9_passing_yards', 'pass_yds', 'Passing yards', 'QB'),
             ('core_bet_type_12_rushing_yards', 'rush_yds', 'Rushing yards', 'RB'),
             ('core_bet_type_16_receiving_yards', 'rec_yds', 'Receiving yards', 'WR'),
             ('core_bet_type_62_anytime_touchdown_scorer', 'anytime_td', 'Anytime touchdown', None)]
# Week-specific: players officially out (or not activated from injured reserve) whose props still sit in the feed.
# Their props are skipped so the card shows the next player instead of a bet that would be voided.
RULED_OUT = {'Zach Charbonnet', 'Treylon Burks', 'Keleki Latu', 'Rashod Bateman', 'Barion Brown', 'Davante Adams', 'Saquon Barkley', 'Will Shipley', 'Darius Cooper', 'Bijan Robinson', 'Drake London', 'Mike Evans', 'Deebo Samuel', 'Deebo Samuel Sr.', 'Carnell Tate', 'Bucky Irving', "Tre' Harris", 'Jalen Reagor', 'Michael Mayer', 'LeQuint Allen Jr.', 'LeQuint Allen', 'Isaac Guerendo', 'TreVeyon Henderson'}   # Week 16: Bateman on commissioner exempt list (Dec 22); Barion Brown ruled out (Dec 22); Adams not activated for Christmas (Dec 23); Barkley to IR, Shipley and Cooper out for Thursday (Dec 23); Bijan Robinson, London, Evans, Samuel, Tate, Irving, Tre' Harris, Reagor ruled out on Friday's final reports (Dec 25); Mayer and LeQuint Allen ruled out Friday night (Dec 25); Guerendo ruled out Saturday (Dec 26), Henderson out again
ROOFED = {'SoFi Stadium'}
def build_props(event_id, T, a, h):
    out = []
    for key, typ, label, pos in PROP_DEFS:
        blk = props_raw.get(key) or {}
        players = {p['id']: p for p in blk.get('players', [])}
        chosen = None
        for b in (PRIMARY, '69', CONSENSUS):
            rows = [o for o in (blk.get('markets') or {}).get(b, []) if o.get('event_id') == event_id and not o.get('is_alt_market') and o.get('player_id') in players and iv(o.get('odds')) is not None]
            if rows: chosen = (b, rows); break
        if not chosen: continue
        b, rows = chosen
        per = {}
        for o in rows: per.setdefault(o['player_id'], {})[o['side']] = o
        for team in (a, h):
            cand = []
            for pid, sides in per.items():
                p = players[pid]
                if T.get(p.get('team_id')) != team: continue
                if p.get('full_name') in RULED_OUT: continue
                if (p.get('full_name') or '').strip().lower() in ('defense', 'd/st', ''): continue   # team-defense TD rows are not players
                if typ == 'anytime_td':
                    o = sides.get('noside') or next(iter(sides.values()))
                    cand.append((iv(o['odds']), {'type': typ, 'label': label, 'player': p['full_name'], 'pos': p.get('position'), 'team': team, 'line': None, 'odds': iv(o['odds']), 'book': BOOKNAME[b]}))
                else:
                    if 'over' not in sides or 'under' not in sides: continue
                    if pos and p.get('position') != pos and typ != 'rec_yds': continue
                    cand.append((-fv(sides['over']['value']), {'type': typ, 'label': label, 'player': p['full_name'], 'pos': p.get('position'), 'team': team,
                                 'line': fv(sides['over']['value']), 'over': iv(sides['over']['odds']), 'under': iv(sides['under']['odds']), 'book': BOOKNAME[b]}))
            cand.sort(key=lambda x: x[0])
            out += [c[1] for c in cand[:(2 if typ == 'anytime_td' else 1)]]
    return out or None

# ---- games --------------------------------------------------------------
an_by_pair = {}
for g in an['games']:
    T = {t['id']: FIX.get(t['abbr'], t['abbr']) for t in g['teams']}
    an_by_pair[(T[g['away_team_id']], T[g['home_team_id']])] = (g, T)

games = []
for e in sorted(sb['events'], key=lambda e: (e['date'], e['id'])):
    c = e['competitions'][0]
    side = {t['homeAway']: t for t in c['competitors']}
    def team(t):
        tm = t['team']; rec = next((r.get('summary') for r in t.get('records', []) if r.get('type') == 'total'), None)
        return {'abbr': tm['abbreviation'], 'name': tm['displayName'], 'short': tm.get('shortDisplayName') or tm.get('name'),
                'color': '#' + (tm.get('color') or '334155'), 'alt_color': '#' + (tm.get('alternateColor') or 'ffffff'), 'record': rec}
    away, home = team(side['away']), team(side['home'])
    a, h = away['abbr'], home['abbr']
    ko = datetime.datetime.fromisoformat(e['date'].replace('Z', '+00:00')).astimezone(PT)
    gid = f"{a}-{h}".lower()
    st = e['status']['type']
    status = 'final' if st.get('completed') else ('in_progress' if st.get('state') == 'in' else 'scheduled')
    g = {'id': gid, 'espn_id': e['id'], 'slot': slot_of(ko), 'away': away, 'home': home,
         'kickoff_iso': ko.isoformat(timespec='minutes'), 'kickoff_pt': ko.strftime('%a %b %-d, %-I:%M %p PT'),
         'venue': (c.get('venue') or {}).get('fullName'),
         'city': ', '.join(x for x in [((c.get('venue') or {}).get('address') or {}).get('city'), ((c.get('venue') or {}).get('address') or {}).get('state')] if x) or None,
         'indoor': (c.get('venue') or {}).get('indoor'), 'tv': c.get('broadcast') or None,
         'status': status, 'final': None, 'espn_url': f"https://www.espn.com/nfl/game/_/gameId/{e['id']}"}
    if status == 'final':
        g['final'] = {'away': int(side['away'].get('score') or 0), 'home': int(side['home'].get('score') or 0)}
    # weather
    w = wx.get(e['id'])
    if g['venue'] in ROOFED:   # ESPN lists SoFi as outdoor, but its fixed roof covers the whole field
        g['indoor'] = True
        g['weather'] = {'summary': 'Under a fixed roof, so rain and wind are not a factor.', 'source': 'ESPN venue info'}
    elif g['indoor']:
        g['weather'] = {'summary': 'Indoors, so weather is not a factor.', 'source': 'ESPN venue info'}
    elif w and 'error' not in w:
        bits = [f"About {w['temp_f']}°F", f"wind up to {w['wind_mph']} mph (gusts {w['gust_mph']})", f"{w['precip_pct']}% chance of rain or snow"]
        g['weather'] = {'summary': 'Outdoors. ' + ', '.join(bits) + '.', 'temp_f': w['temp_f'], 'wind_mph': w['wind_mph'], 'gust_mph': w['gust_mph'],
                        'precip_pct': w['precip_pct'], 'source': 'Open-Meteo forecast'}
    else:
        g['weather'] = None
    # markets
    mk = {}; T = {}; ag = None
    if (a, h) in an_by_pair:
        ag, T = an_by_pair[(a, h)]; mk = ag.get('markets') or {}
    markets = {k: pick(mk, 'event', k, T, a, h) for k in ('spread', 'moneyline', 'total', 'team_totals')}
    live = status == 'in_progress'
    if live:
        # once a game kicks off the Action Network rows turn into in-game prices. Do not show those as the board line:
        # use ESPN's pre-game DraftKings entry (its closing line) and blank everything that cannot be confirmed as pre-game.
        markets = {k: None for k in markets}
    # fallback for main lines: ESPN's DraftKings feed (the pre-game entry, not "DraftKings - Live Odds")
    eitems = (eodds.get(e['id']) or {}).get('items', [])
    it = next((x for x in eitems if (x.get('provider') or {}).get('name') == 'DraftKings'), None)
    if it is None and not live: it = next(iter(eitems), None)
    if it:
        ao, ho = it.get('awayTeamOdds', {}), it.get('homeTeamOdds', {})
        def cur(x, k): return ((x.get('current') or {}).get(k) or {}).get('american')
        if not markets['spread'] and cur(ho, 'pointSpread'):
            try:
                hs = float(cur(ho, 'pointSpread').replace('PK', '0').replace('EVEN', '0'))
                markets['spread'] = {'away': {'line': -hs, 'odds': iv(ao.get('spreadOdds'))}, 'home': {'line': hs, 'odds': iv(ho.get('spreadOdds'))}, 'book': 'DraftKings'}
            except Exception: pass
        if not markets['moneyline'] and iv(ao.get('moneyLine')) and iv(ho.get('moneyLine')):
            markets['moneyline'] = {'away': iv(ao['moneyLine']), 'home': iv(ho['moneyLine']), 'book': 'DraftKings'}
        if not markets['total'] and it.get('overUnder'):
            markets['total'] = {'line': fv(it['overUnder']), 'over': iv(it.get('overOdds')), 'under': iv(it.get('underOdds')), 'book': 'DraftKings'}
    fh = {k: None if live else pick(mk, 'firsthalf', k, T, a, h) for k in ('spread', 'moneyline', 'total')}
    markets['first_half'] = fh if any(fh.values()) else None
    markets['props'] = build_props(ag['id'], T, a, h) if ag and not live else None
    if status != 'scheduled':
        for k in ('spread', 'moneyline', 'total'):
            if markets[k]: markets[k]['book'] = 'DraftKings (closing line)'
    g['_detail'] = st.get('shortDetail') or st.get('detail')
    g['_score'] = {x: int(side[x].get('score') or 0) for x in ('away', 'home')}
    g['markets'] = markets
    # book comparison
    books = []
    for bid, name in ([] if live else BOOKS):
        pm = parse_market((mk.get(str(bid)) or {}).get('event'), T, a, h)
        if any(pm[k] for k in ('spread', 'moneyline', 'total')):
            # finished game: books that pulled their pre-game board leave half-empty or in-game rows; keep only complete closing rows
            if status == 'final' and not all(pm[k] for k in ('spread', 'moneyline', 'total')): continue
            books.append({'book': name, 'spread': pm['spread'], 'moneyline': pm['moneyline'], 'total': pm['total']})
    g['books'] = books or None
    # open
    op = parse_market((mk.get(OPEN) or {}).get('event'), T, a, h)
    g['line_open'] = {'spread': op['spread'], 'moneyline': op['moneyline'], 'total': op['total'], 'source': 'Action Network "Open" line'} if any(op[k] for k in ('spread', 'moneyline', 'total')) else None
    # public betting (Action Network tracked bets, attached to the consensus line)
    pb = None
    ev = (mk.get(CONSENSUS) or {}).get('event') or {}
    def pct(o, k):
        v = ((o.get('bet_info') or {}).get(k) or {}).get('percent')
        return int(v) if isinstance(v, (int, float)) and v > 0 else None
    s = {T.get(o.get('team_id')): o for o in ev.get('spread', [])}; m = {T.get(o.get('team_id')): o for o in ev.get('moneyline', [])}; t = {o.get('side'): o for o in ev.get('total', [])}
    def two(d, k1, k2, n1, n2):
        if k1 not in d or k2 not in d: return None
        r = {f'{n1}_tickets': pct(d[k1], 'tickets'), f'{n1}_money': pct(d[k1], 'money'), f'{n2}_tickets': pct(d[k2], 'tickets'), f'{n2}_money': pct(d[k2], 'money')}
        # a side showing 0% just means the other side has 100%; fill from the complement
        for x, y in ((n1, n2), (n2, n1)):
            for kind in ('tickets', 'money'):
                if r[f'{x}_{kind}'] is None and r[f'{y}_{kind}'] is not None: r[f'{x}_{kind}'] = 100 - r[f'{y}_{kind}']
        return r if any(v is not None for v in r.values()) else None
    pbs, pbm, pbt = two(s, a, h, 'away', 'home'), two(m, a, h, 'away', 'home'), two(t, 'over', 'under', 'over', 'under')
    if pbs or pbm or pbt:
        pb = {'spread': pbs, 'moneyline': pbm, 'total': pbt, 'sample_bets': ag.get('num_bets') if ag else None, 'source': 'Action Network tracked bets'}
    g['public_betting'] = pb
    # ESPN matchup predictor
    pr = (summ.get(e['id']) or {}).get('predictor') or {}
    try: g['predictor'] = {'away_pct': float(pr['awayTeam']['gameProjection']), 'home_pct': float(pr['homeTeam']['gameProjection']), 'source': 'ESPN Matchup Predictor'}
    except Exception: g['predictor'] = None
    games.append(g)

G = {g['id']: g for g in games}

# ---- parlays & teasers (legs point at board lines; prices copied from the primary book) -------------
def leg(gid, market, side):
    g = G[gid]; m = g['markets'].get(market)
    if not m: return None
    if market == 'moneyline':
        return {'game_id': gid, 'market': 'moneyline', 'side': side, 'pick': f"{g[side]['short']} to win (moneyline)", 'odds': m[side], 'book': m.get('book')}
    if market == 'spread':
        ln = m[side]['line']
        return {'game_id': gid, 'market': 'spread', 'side': side, 'line': ln, 'pick': f"{g[side]['short']} {ln:+g} (spread)", 'odds': m[side]['odds'], 'book': m.get('book')}
    if market == 'total':
        return {'game_id': gid, 'market': 'total', 'side': side, 'line': m['line'], 'pick': f"{side.title()} {m['line']:g} total points", 'odds': m[side], 'book': m.get('book')}

def pred(gid, side):
    p = G[gid].get('predictor'); return None if not p else p[f'{side}_pct']

PARLAY_PLAN = json.load(open(os.path.join(ROOT, 'tools', 'parlay_plan.json')))
parlays = []
for p in PARLAY_PLAN['parlays']:
    legs = [leg(*x) for x in p['legs'] if x[0] in G and G[x[0]]['status'] == 'scheduled']
    legs = [x for x in legs if x and x['odds'] is not None]
    if len(legs) < 2: continue
    for x in legs:
        pc = pred(x['game_id'], x['side']) if x['side'] in ('away', 'home') else None
        if pc is not None: x['model_win_pct'] = pc
    parlays.append({'id': p['id'], 'label': p['label'], 'title': p['title'], 'why': p['why'], 'risk': p.get('risk'), 'legs': legs})
teasers = []
for t in PARLAY_PLAN['teasers']:
    legs = []
    for gid, side in t['legs']:
        m = G.get(gid, {}).get('markets', {}).get('spread') if G.get(gid, {}).get('status') == 'scheduled' else None
        if m: legs.append({'game_id': gid, 'side': side, 'team': G[gid][side]['short'], 'line': m[side]['line'], 'book': m.get('book')})
    if len(legs) >= 2:
        teasers.append({'id': t['id'], 'label': t['label'], 'points': 6, 'legs': legs, 'price': None, 'price_note': 'Price varies by book', 'why': t['why']})

now = datetime.datetime.now(PT)
try: now = datetime.datetime.fromisoformat(pulled['action_network'])
except Exception: pass
meta = {
    'updated_at': now.isoformat(timespec='seconds'),
    'updated_at_pt': now.strftime('%A, %B %-d, %Y at %-I:%M %p PT'),
    'season': 2026, 'week': 16, 'week_label': 'Week 16',
    'week_start': '2026-12-24', 'week_end': '2026-12-28',
    'primary_book': 'DraftKings', 'byes': [],
    'sources': [
        {'name': 'ESPN NFL scoreboard', 'url': 'https://www.espn.com/nfl/scoreboard/_/week/16/year/2026/seasontype/2', 'what': 'Schedule, kickoff times, TV, stadiums, team records.'},
        {'name': 'ESPN game pages', 'url': 'https://www.espn.com/nfl/scoreboard/_/week/16/year/2026/seasontype/2', 'what': 'Matchup Predictor win chances and DraftKings lines used as a cross-check.'},
        {'name': 'Action Network NFL odds', 'url': 'https://www.actionnetwork.com/nfl/odds', 'what': 'Spread, moneyline, total, first-half lines and team totals from DraftKings, FanDuel, BetMGM, Caesars, bet365, BetRivers and Fanatics (New Jersey prices), plus opening lines.'},
        {'name': 'Action Network public betting', 'url': 'https://www.actionnetwork.com/nfl/public-betting', 'what': 'Share of bets (tickets) and share of dollars (money) on each side, from bets tracked in their app.'},
        {'name': 'Action Network player props', 'url': 'https://www.actionnetwork.com/nfl/props', 'what': 'Passing, rushing and receiving yards and anytime touchdown prices (DraftKings first, then FanDuel, then consensus).'},
        {'name': 'ESPN NFL injuries', 'url': 'https://www.espn.com/nfl/injuries', 'what': 'Injury statuses and team updates.'},
        {'name': 'Open-Meteo', 'url': 'https://open-meteo.com/', 'what': 'Kickoff-time weather forecast for outdoor stadiums.'},
    ],
    'pulled_at': pulled,
}
DETAIL = {g['id']: (g.pop('_detail'), g.pop('_score')) for g in games}
out = {'meta': meta, 'games': games, 'parlays': parlays, 'teasers': teasers}
json.dump(out, open(os.path.join(ROOT, 'data', 'odds.json'), 'w'), indent=1, allow_nan=False)

# ---- news ----------------------------------------------------------------
stamp = now.isoformat(timespec='seconds')
items = []
def add(gid, typ, headline, summary, src, url, when=stamp, auto=True):
    items.append({'id': None, 'game_id': gid, 'type': typ, 'published_at': when, 'headline': headline, 'summary': summary,
                  'source_name': src, 'source_url': url, 'auto': auto})

manual = json.load(open(os.path.join(ROOT, 'tools', 'news_manual.json')))
MANUAL_FINALS = {it['game_id'] for it in manual['items'] if it['headline'].startswith('Final')}
for g in games:
    a, h = g['away'], g['home']; m = g['markets']; op = g.get('line_open') or {}
    nm = f"{a['short']} at {h['short']}"
    if g['status'] == 'in_progress':
        det, sc = DETAIL[g['id']]
        add(g['id'], 'Other', f"{nm} is under way: {a['short']} {sc['away']}, {h['short']} {sc['home']} ({det}) at {now.strftime('%-I:%M %p PT')}",
            "The score is from the time of this update and will be out of date quickly. The spread, moneyline and total on this game's card are DraftKings' closing (pre-game) lines, not live prices; the sportsbook comparison, first-half lines, team totals and props are hidden because the feeds now show in-game numbers.",
            'ESPN', g['espn_url'])
    if g['status'] == 'final' and g.get('final') and g['id'] not in MANUAL_FINALS:
        fa, fh_ = g['final']['away'], g['final']['home']
        win, lose = (a, h) if fa > fh_ else (h, a)
        head = f"Final: {win['short']} {max(fa, fh_)}, {lose['short']} {min(fa, fh_)}" if fa != fh_ else f"Final: {a['short']} {fa}, {h['short']} {fh_} (tie)"
        bits = []; pbs = (g.get('public_betting') or {}).get('spread') or {}; pbt = (g.get('public_betting') or {}).get('total') or {}
        if m.get('spread'):
            hl = m['spread']['home']['line']; d = fh_ - fa + hl
            if d == 0: bits.append(f"The closing spread ({h['short']} {hl:+g}) was a push, so spread bets were refunded.")
            else:
                sd, tm = ('home', h) if d > 0 else ('away', a); ln = m['spread'][sd]['line']
                tk = pbs.get(f'{sd}_tickets')
                bits.append(f"The {tm['short']} covered the closing spread of {ln:+g}" + (f" ({tk}% of spread bets were on them)." if tk is not None else "."))
                head += f". {tm['short']} covered {ln:+g}"
        if m.get('moneyline') and fa != fh_:
            pr = m['moneyline']['away' if fa > fh_ else 'home']
            if pr is not None: bits.append(f"The {win['short']} closed at {pr:+d} to win.")
        if m.get('total'):
            tl = m['total']['line']; pts = fa + fh_
            if pts == tl: bits.append(f"The total landed exactly on {tl:g}, a push.")
            else:
                ou = 'over' if pts > tl else 'under'; tk = pbt.get(f'{ou}_tickets')
                bits.append(f"{pts} points were scored, so the game went {ou} the closing total of {tl:g}" + (f" ({tk}% of total bets were on the {ou})." if tk is not None else "."))
                head += f" and the game went {ou} {tl:g}"
        bits.append("The numbers on this game's card are the closing lines, not live prices.")
        add(g['id'], 'Other', head, ' '.join(bits), 'ESPN', g['espn_url'])
    if g['status'] != 'scheduled': continue   # no auto line-move/weather items once a game has started or finished
    # line move (spread and/or total, one item per game)
    parts = []; heads = []
    def fav(hl):
        if hl == 0: return "pick'em"
        return f"{h['short'] if hl < 0 else a['short']} -{abs(hl):g}"
    if m.get('spread') and op.get('spread'):
        now_h, open_h = m['spread']['home']['line'], op['spread']['home']['line']
        d = now_h - open_h
        if abs(d) >= 2:
            flipped = now_h * open_h < 0
            toward = a['short'] if d > 0 else h['short']
            heads.append(f"spread opened {fav(open_h)}, now {fav(now_h)}")
            parts.append(("The favorite has flipped. " if flipped else "") + f"The spread has moved {abs(d):g} points toward the {toward} since it first opened.")
    if m.get('total') and op.get('total'):
        d = m['total']['line'] - op['total']['line']
        if abs(d) >= 3:
            heads.append(f"total opened {op['total']['line']:g}, now {m['total']['line']:g}")
            parts.append(f"The over/under is {'up' if d > 0 else 'down'} {abs(d):g} points, so bettors now expect {'more' if d > 0 else 'less'} scoring.")
    if heads:
        add(g['id'], 'Line move', f"{nm}: " + '; '.join(heads),
            ' '.join(parts) + " Many opening numbers were posted well before this week, so part of the move reflects how the season has gone.",
            'Action Network odds', 'https://www.actionnetwork.com/nfl/odds')
    # public vs sharp
    pb = (g.get('public_betting') or {}).get('spread')
    if pb and None not in pb.values():
        for sd, tm in (('away', a), ('home', h)):
            tk, mo = pb[f'{sd}_tickets'], pb[f'{sd}_money']
            if mo - tk >= 15:
                add(g['id'], 'Public vs sharp money', f"{nm}: bigger bets are on the {tm['short']}",
                    f"The {tm['short']} have {tk}% of the spread bets but {mo}% of the dollars. When the money share is much bigger than the bet count, larger bettors are on that side.",
                    'Action Network public betting', 'https://www.actionnetwork.com/nfl/public-betting')
            elif tk >= 75:
                add(g['id'], 'Public vs sharp money', f"{nm}: {tk}% of spread bets are on the {tm['short']}",
                    f"This is one of the most one-sided games for the public this week ({tk}% of bets, {mo}% of dollars). Heavy public sides often get a slightly worse number, so shop for the best line.",
                    'Action Network public betting', 'https://www.actionnetwork.com/nfl/public-betting')
    # weather
    w = g.get('weather') or {}
    if w.get('gust_mph') is not None:
        wet, windy, cold = w['precip_pct'] >= 60, w['gust_mph'] >= 20, w['temp_f'] <= 34
        if wet or windy or cold:
            tags = [x for x, ok in (('rain likely', wet), ('gusty wind', windy), ('freezing cold', cold)) if ok]
            add(g['id'], 'Weather', f"{nm}: {' and '.join(tags)} in the forecast",
                f"Forecast at kickoff: about {w['temp_f']}°F, gusts to {w['gust_mph']} mph, {w['precip_pct']}% chance of rain or snow. Wind and rain make passing and kicking harder, which can favor the under. Forecasts this far out will change.",
                'Open-Meteo forecast', 'https://open-meteo.com/')

manual = json.load(open(os.path.join(ROOT, 'tools', 'news_manual.json')))
for it in manual['items']:
    if it['game_id'] != 'league' and it['game_id'] not in G:
        print('WARN manual news references unknown game', it['game_id'], file=sys.stderr); continue
    items.append(dict({'id': None, 'auto': False}, **it))
items.sort(key=lambda x: datetime.datetime.fromisoformat(x['published_at']), reverse=True)
for i, it in enumerate(items):
    it['id'] = f"n{len(items) - i:03d}"
json.dump({'updated_at': stamp, 'items': items}, open(os.path.join(ROOT, 'data', 'news.json'), 'w'), indent=1, allow_nan=False, ensure_ascii=False)
print('games', len(games), 'parlays', len(parlays), 'teasers', len(teasers), 'news', len(items))
