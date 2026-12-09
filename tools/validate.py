#!/usr/bin/env python3
"""Validate data/odds.json and data/news.json. Exits non-zero on any failure.
Usage: python3 tools/validate.py"""
import json, os, sys, math, datetime

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
errors, warnings = [], []
def err(m): errors.append(m)
def warn(m): warnings.append(m)

def load(name):
    p = os.path.join(ROOT, 'data', name)
    try:
        # parse_constant rejects NaN / Infinity, which are not valid JSON
        return json.load(open(p, encoding='utf-8'), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f'{c} is not allowed')))
    except Exception as e:
        err(f'{name}: cannot read as JSON: {e}'); return None

def walk(x, path, fn):
    fn(x, path)
    if isinstance(x, dict):
        for k, v in x.items(): walk(v, f'{path}.{k}', fn)
    elif isinstance(x, list):
        for i, v in enumerate(x): walk(v, f'{path}[{i}]', fn)

def no_nan(x, path):
    if isinstance(x, float) and not math.isfinite(x): err(f'{path}: NaN/Infinity')

def iso(s, path, need_tz=True):
    if not isinstance(s, str): err(f'{path}: missing or not a string'); return None
    try:
        d = datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception:
        err(f'{path}: not an ISO date-time: {s!r}'); return None
    if need_tz and d.tzinfo is None: err(f'{path}: needs a time-zone offset: {s!r}')
    return d

def odds_ok(v, path, required=False):
    """American odds: int (not bool), abs >= 100, or None."""
    if v is None:
        if required: err(f'{path}: odds required')
        return
    if isinstance(v, bool) or not isinstance(v, int): err(f'{path}: odds must be an integer or null, got {v!r}'); return
    if abs(v) < 100: err(f'{path}: odds {v} is not valid American odds')

def line_ok(v, path):
    if v is None: return
    if isinstance(v, bool) or not isinstance(v, (int, float)): err(f'{path}: line must be a number or null, got {v!r}')

def check_spread(m, path):
    if m is None: return
    for s in ('away', 'home'):
        if not isinstance(m.get(s), dict): err(f'{path}.{s}: missing'); continue
        line_ok(m[s].get('line'), f'{path}.{s}.line'); odds_ok(m[s].get('odds'), f'{path}.{s}.odds')
    try:
        if m['away']['line'] is not None and m['home']['line'] is not None and abs(m['away']['line'] + m['home']['line']) > 1e-9:
            err(f'{path}: away and home lines should mirror each other')
    except Exception: pass
def check_ml(m, path):
    if m is None: return
    odds_ok(m.get('away'), f'{path}.away'); odds_ok(m.get('home'), f'{path}.home')
def check_total(m, path):
    if m is None: return
    line_ok(m.get('line'), f'{path}.line'); odds_ok(m.get('over'), f'{path}.over'); odds_ok(m.get('under'), f'{path}.under')
    if m.get('line') is not None and not (20 <= m['line'] <= 80) and 'first_half' not in path and 'team_totals' not in path:
        warn(f'{path}: unusual total {m["line"]}')

odds = load('odds.json'); news = load('news.json')
game_ids = set()
if odds is not None:
    walk(odds, 'odds', no_nan)
    meta = odds.get('meta')
    if not isinstance(meta, dict): err('odds.meta: missing')
    else:
        iso(meta.get('updated_at'), 'odds.meta.updated_at')
        for k in ('updated_at_pt', 'week_label', 'week_start', 'week_end'):
            if not meta.get(k): err(f'odds.meta.{k}: missing')
        if not isinstance(meta.get('season'), int): err('odds.meta.season: must be an integer')
        src = meta.get('sources')
        if not isinstance(src, list) or not src: err('odds.meta.sources: need at least one source')
        else:
            for i, s in enumerate(src):
                if not s.get('name') or not str(s.get('url', '')).startswith('http'): err(f'odds.meta.sources[{i}]: needs name and http url')
    games = odds.get('games')
    if not isinstance(games, list): err('odds.games: missing'); games = []
    if not (10 <= len(games) <= 18): err(f'odds.games: expected about 15 games (10-18), found {len(games)}')
    for i, g in enumerate(games):
        p = f'odds.games[{i}]'
        gid = g.get('id')
        if not gid or not isinstance(gid, str): err(f'{p}.id: missing'); continue
        if gid in game_ids: err(f'{p}.id: duplicate {gid}')
        game_ids.add(gid); p = f'odds.games[{gid}]'
        for s in ('away', 'home'):
            t = g.get(s)
            if not isinstance(t, dict): err(f'{p}.{s}: missing'); continue
            for k in ('abbr', 'name', 'color'):
                if not t.get(k): err(f'{p}.{s}.{k}: missing')
        iso(g.get('kickoff_iso'), f'{p}.kickoff_iso')
        if g.get('status') not in ('scheduled', 'in_progress', 'final'): err(f'{p}.status: must be scheduled, in_progress or final')
        if g.get('status') == 'final' and not (isinstance(g.get('final'), dict) and all(isinstance(g['final'].get(s), int) for s in ('away', 'home'))):
            err(f'{p}.final: finished games need integer away/home scores')
        if g.get('indoor') not in (True, False, None): err(f'{p}.indoor: must be true, false or null')
        m = g.get('markets')
        if not isinstance(m, dict): err(f'{p}.markets: missing (use nulls inside for unavailable markets)'); continue
        check_spread(m.get('spread'), f'{p}.markets.spread'); check_ml(m.get('moneyline'), f'{p}.markets.moneyline'); check_total(m.get('total'), f'{p}.markets.total')
        fh = m.get('first_half')
        if fh is not None:
            check_spread(fh.get('spread'), f'{p}.markets.first_half.spread'); check_ml(fh.get('moneyline'), f'{p}.markets.first_half.moneyline'); check_total(fh.get('total'), f'{p}.markets.first_half.total')
        tt = m.get('team_totals')
        if tt is not None:
            for s in ('away', 'home'): check_total(tt.get(s), f'{p}.markets.team_totals.{s}')
        for j, pr in enumerate(m.get('props') or []):
            pp = f'{p}.markets.props[{j}]'
            if not pr.get('player') or not pr.get('type'): err(f'{pp}: needs player and type')
            line_ok(pr.get('line'), f'{pp}.line')
            for k in ('odds', 'over', 'under'): odds_ok(pr.get(k), f'{pp}.{k}')
        for j, b in enumerate(g.get('books') or []):
            bp = f'{p}.books[{j}]'
            if not b.get('book'): err(f'{bp}.book: missing')
            check_spread(b.get('spread'), f'{bp}.spread'); check_ml(b.get('moneyline'), f'{bp}.moneyline'); check_total(b.get('total'), f'{bp}.total')
        lo = g.get('line_open')
        if lo is not None:
            check_spread(lo.get('spread'), f'{p}.line_open.spread'); check_ml(lo.get('moneyline'), f'{p}.line_open.moneyline'); check_total(lo.get('total'), f'{p}.line_open.total')
        pb = g.get('public_betting')
        if pb is not None:
            for mk in ('spread', 'moneyline', 'total'):
                for k, v in (pb.get(mk) or {}).items():
                    if v is not None and not (isinstance(v, int) and 0 <= v <= 100): err(f'{p}.public_betting.{mk}.{k}: must be 0-100 or null')
        if g.get('status') == 'scheduled' and not (m.get('spread') or m.get('moneyline') or m.get('total')): warn(f'{p}: no main lines at all')
    for i, pl in enumerate(odds.get('parlays') or []):
        p = f'odds.parlays[{i}]'
        if not pl.get('id') or not pl.get('label'): err(f'{p}: needs id and label')
        legs = pl.get('legs') or []
        if len(legs) < 2: err(f'{p}.legs: a parlay needs at least 2 legs')
        for j, l in enumerate(legs):
            if l.get('game_id') not in game_ids: err(f'{p}.legs[{j}].game_id: unknown game {l.get("game_id")!r}')
            if not l.get('pick'): err(f'{p}.legs[{j}].pick: missing')
            odds_ok(l.get('odds'), f'{p}.legs[{j}].odds', required=True)
    for i, t in enumerate(odds.get('teasers') or []):
        p = f'odds.teasers[{i}]'
        for j, l in enumerate(t.get('legs') or []):
            if l.get('game_id') not in game_ids: err(f'{p}.legs[{j}].game_id: unknown game {l.get("game_id")!r}')
            line_ok(l.get('line'), f'{p}.legs[{j}].line')
            if l.get('line') is None: err(f'{p}.legs[{j}].line: required')
        odds_ok(t.get('price'), f'{p}.price')

TYPES = {'Injury', 'Weather', 'QB status', 'Line move', 'Public vs sharp money', 'Other'}
if news is not None:
    walk(news, 'news', no_nan)
    items = news.get('items')
    if not isinstance(items, list): err('news.items: missing'); items = []
    seen = set()
    for i, n in enumerate(items):
        p = f'news.items[{i}]'
        for k in ('id', 'game_id', 'type', 'published_at', 'headline', 'summary', 'source_name', 'source_url'):
            if not n.get(k): err(f'{p}.{k}: missing')
        if n.get('id') in seen: err(f'{p}.id: duplicate {n.get("id")}')
        seen.add(n.get('id'))
        if n.get('type') not in TYPES: err(f'{p}.type: {n.get("type")!r} is not one of {sorted(TYPES)}')
        if n.get('game_id') != 'league' and n.get('game_id') not in game_ids: err(f'{p}.game_id: unknown game {n.get("game_id")!r}')
        iso(n.get('published_at'), f'{p}.published_at')
        if n.get('source_url') and not str(n['source_url']).startswith('http'): err(f'{p}.source_url: must start with http')
    if not items: warn('news.items is empty')

for w in warnings: print('WARN ', w)
for e in errors: print('ERROR', e)
if errors:
    print(f'FAILED: {len(errors)} error(s), {len(warnings)} warning(s)'); sys.exit(1)
print(f'OK: {len(game_ids)} games, {len((odds or {}).get("parlays") or [])} parlays, {len((news or {}).get("items") or [])} news items, {len(warnings)} warning(s)')
