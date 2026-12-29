#!/usr/bin/env python3
"""Pull raw feeds into data/raw/. Run from repo root: python3 tools/fetch_raw.py"""
import json, urllib.request, gzip, os, time, datetime, zoneinfo, concurrent.futures as cf
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'raw')
os.makedirs(RAW, exist_ok=True)
PT = zoneinfo.ZoneInfo('America/Los_Angeles')
DATES = ['20261231', '20270101', '20270102', '20270103', '20270104']
AN_BOOKS = '15,30,68,69,71,75,79,123,247,347,1005,2988'

def get(u, tries=3):
    err = None
    for _ in range(tries):
        try:
            r = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'gzip'})
            b = urllib.request.urlopen(r, timeout=40).read()
            try: b = gzip.decompress(b)
            except Exception: pass
            return json.loads(b)
        except Exception as e:
            err = e; time.sleep(1.5)
    return {'error': str(err), 'url': u}

def save(name, obj):
    json.dump(obj, open(os.path.join(RAW, name), 'w'), separators=(',', ':'))

stamp = {}
def now(): return datetime.datetime.now(PT).isoformat(timespec='seconds')

# ESPN scoreboard
events = []
for d in DATES:
    sb = get(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={d}')
    events += sb.get('events', [])
    week = sb.get('week'); season = sb.get('season')
save('espn_scoreboard.json', {'events': events, 'week': week, 'season': season})
stamp['espn_scoreboard'] = now()
ids = [e['id'] for e in events]
print('events', len(ids))

# ESPN odds (DraftKings) + summary (trimmed) + props
def per_event(i):
    odds = get(f'https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/events/{i}/competitions/{i}/odds?limit=20')
    s = get(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={i}')
    summ = {k: s.get(k) for k in ('gameInfo', 'predictor', 'injuries', 'broadcasts', 'againstTheSpread', 'pickcenter', 'header', 'news') if k in s}
    return i, odds, summ
with cf.ThreadPoolExecutor(5) as ex:
    res = list(ex.map(per_event, ids))
save('espn_odds.json', {i: o for i, o, _ in res})
save('espn_summary.json', {i: s for i, _, s in res})
stamp['espn_odds'] = now()

# Action Network scoreboard (multi-book, full game + first half)
an = get(f'https://api.actionnetwork.com/web/v2/scoreboard/nfl?bookIds={AN_BOOKS}&week=17&seasonType=reg&periods=event,firsthalf')
save('an_scoreboard.json', an)
stamp['action_network'] = now()
books = get('https://api.actionnetwork.com/web/v1/books')
want = set(int(x) for x in AN_BOOKS.split(','))
bl = books.get('books', books) if isinstance(books, dict) else books
save('an_books.json', [{'id': b['id'], 'display_name': b.get('display_name'), 'parent_name': b.get('parent_name')} for b in bl if b.get('id') in want])
print('an games', len(an.get('games', [])))

# Action Network player props (consensus, DraftKings, FanDuel, BetMGM)
PROP_TYPES = ['core_bet_type_9_passing_yards', 'core_bet_type_12_rushing_yards',
              'core_bet_type_16_receiving_yards', 'core_bet_type_62_anytime_touchdown_scorer']
props = {}
for t in PROP_TYPES:
    d = get(f'https://api.actionnetwork.com/web/v2/scoreboard/nfl/markets?week=17&seasonType=reg&bookIds=15,68,69,75&customPickTypes={t}')
    keep = ('book_id', 'type', 'side', 'player_id', 'odds', 'value', 'event_id', 'is_alt_market', 'line_status')
    mk = {}
    for book, per in (d.get('markets') or {}).items():
        mk[book] = [{k: o.get(k) for k in keep} for o in (per.get('event') or {}).get(t, [])]
    props[t] = {'markets': mk, 'players': [{k: p.get(k) for k in ('id', 'full_name', 'position', 'team_id')} for p in d.get('players') or []]}
    print(t, {b: len(v) for b, v in mk.items()})
save('an_props.json', props)

# Open-Meteo weather at outdoor stadiums (kickoff hour, local time)
WX = {'CIN': (39.095, -84.516), 'JAX': (30.324, -81.637), 'CLE': (41.506, -81.699), 'TEN': (36.166, -86.771),
      'MIA': (25.958, -80.239), 'NYJ': (40.813, -74.074), 'TB': (27.976, -82.503), 'CAR': (35.226, -80.853),
      'CHI': (41.862, -87.617), 'SF': (37.403, -121.970), 'NE': (42.091, -71.264), 'GB': (44.501, -88.062)}   # Week 17 outdoor home stadiums; ATL, DAL, ARI and LAC (SoFi fixed roof) play under a roof
wx = {}
for e in events:
    c = e['competitions'][0]
    home = [t for t in c['competitors'] if t['homeAway'] == 'home'][0]['team']['abbreviation']
    if home not in WX: continue
    la, lo = WX[home]
    ko = datetime.datetime.fromisoformat(e['date'].replace('Z', '+00:00'))
    day = ko.strftime('%Y-%m-%d'); nxt = (ko + datetime.timedelta(days=1)).strftime('%Y-%m-%d')
    d = get(f'https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&hourly=temperature_2m,precipitation_probability,precipitation,wind_speed_10m,wind_gusts_10m,snowfall&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch&timezone=UTC&start_date={day}&end_date={nxt}')
    h = d.get('hourly') or {}
    try:
        i = h['time'].index(ko.strftime('%Y-%m-%dT%H:00'))
        # average/max over the ~3 game hours
        sl = slice(i, i + 4)
        wx[e['id']] = {'home': home, 'temp_f': round(sum(h['temperature_2m'][sl]) / 4), 'precip_pct': max(h['precipitation_probability'][sl]),
                       'wind_mph': round(max(h['wind_speed_10m'][sl])), 'gust_mph': round(max(h['wind_gusts_10m'][sl])), 'snow_in': round(sum(h['snowfall'][sl]), 2)}
    except Exception as ex:
        wx[e['id']] = {'home': home, 'error': str(ex) or str(d)[:100]}
save('open_meteo.json', wx)
stamp['open_meteo'] = now()
print('wx', wx)

# ESPN injuries (trimmed: big feed)
inj = get('https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries')
out = []
for t in inj.get('injuries', []):
    out.append({'team': t.get('displayName'), 'injuries': [{
        'name': x['athlete'].get('displayName'), 'pos': (x['athlete'].get('position') or {}).get('abbreviation'),
        'status': x.get('status'), 'type': (x.get('details') or {}).get('type'), 'date': x.get('date'),
        'short': x.get('shortComment')} for x in t.get('injuries', [])]})
save('espn_injuries.json', {'timestamp': inj.get('timestamp'), 'teams': out})
stamp['espn_injuries'] = now()
save('pulled_at.json', stamp)
print(stamp)
