/* NFL Odds Board. Vanilla JS, no build step.
   Reads data/odds.json and data/news.json and renders everything.
   Every optional field may be missing: show "Not available" instead of breaking. */
(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };
  var state = { games: [], byId: {}, news: [], slot: 'all', newsType: 'all', newsGame: '', newsShown: 12, legs: [] };

  var SLOT_LABEL = { thu: 'Thursday night', sun_early: 'Sunday early', sun_late: 'Sunday late', mon: 'Monday night', sat: 'Saturday', fri: 'Friday' };
  var SLOT_ORDER = ['thu', 'fri', 'sat', 'sun_early', 'sun_late', 'mon'];
  var NEWS_PRIORITY = ['QB status', 'Injury', 'Weather', 'Public vs sharp money', 'Line move', 'Other'];
  var NEWS_CLASS = { 'Injury': 'injury', 'Weather': 'weather', 'QB status': 'qb', 'Line move': 'move', 'Public vs sharp money': 'money', 'Other': 'other' };

  /* ---------- small helpers ---------- */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function isNum(x) { return typeof x === 'number' && isFinite(x); }
  function fmtOdds(o) { return isNum(o) ? (o > 0 ? '+' + o : '−' + Math.abs(o)) : null; }
  function fmtLine(n) { return !isNum(n) ? null : n === 0 ? 'PK' : (n > 0 ? '+' + n : '−' + Math.abs(n)); }
  function fmtNum(n) { return isNum(n) ? String(n) : null; }
  function money(x) { return '$' + x.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function na(text) { return '<span class="na">' + (text || 'Not available') + '</span>'; }
  function toDecimal(o) { return o > 0 ? 1 + o / 100 : 1 + 100 / Math.abs(o); }
  function toAmerican(d) {
    if (!(d > 1)) return null;
    return d >= 2 ? Math.round((d - 1) * 100) : -Math.round(100 / (d - 1));
  }
  function combine(oddsList) {
    var d = 1;
    for (var i = 0; i < oddsList.length; i++) { if (!isNum(oddsList[i]) || oddsList[i] === 0) return null; d *= toDecimal(oddsList[i]); }
    return { decimal: d, american: toAmerican(d) };
  }
  var PT_DATE = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Los_Angeles', weekday: 'short', month: 'short', day: 'numeric' });
  var PT_TIME = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Los_Angeles', hour: 'numeric', minute: '2-digit' });
  function ptDate(iso) { var d = new Date(iso); return isNaN(d) ? '' : PT_DATE.format(d); }
  function ptTime(iso) { var d = new Date(iso); return isNaN(d) ? '' : PT_TIME.format(d) + ' PT'; }

  function badge(team, size) {
    team = team || {};
    var abbr = esc(team.abbr || '?');
    var color = /^#[0-9a-fA-F]{3,8}$/.test(team.color || '') ? team.color : '#334155';
    return '<span class="badge ' + (size || '') + '" style="--team:' + color + '">' +
      '<span class="badge-txt">' + abbr + '</span>' +
      '<img src="https://a.espncdn.com/i/teamlogos/nfl/500/' + abbr.toLowerCase() + '.png" alt="" loading="lazy" ' +
      'onload="this.parentNode.classList.add(\'has-logo\')" onerror="this.remove()"></span>';
  }

  /* ---------- parlay slip ---------- */
  function legKey(l) { return l.game_id ? l.game_id + '|' + l.market : 'manual|' + l.uid; }
  function hasLeg(key, side) { return state.legs.some(function (l) { return legKey(l) === key && l.side === side; }); }
  function toggleLeg(leg) {
    var key = legKey(leg), same = hasLeg(key, leg.side);
    state.legs = state.legs.filter(function (l) { return legKey(l) !== key; });   // one pick per game + bet type
    if (!same) state.legs.push(leg);
    renderCalc(); syncPickButtons();
  }
  function pickBtn(g, market, side, top, odds, label) {
    if (!isNum(odds)) return na('N/A');
    var leg = { game_id: g.id, market: market, side: side, odds: odds, label: label };
    return '<button type="button" class="pick" data-key="' + esc(g.id + '|' + market) + '" data-side="' + esc(side) + '" data-leg="' + esc(JSON.stringify(leg)) +
      '" aria-pressed="false" aria-label="' + esc(label + ', ' + fmtOdds(odds) + '. Add to parlay calculator') + '">' +
      (top ? '<span class="pick-line">' + esc(top) + '</span>' : '') + '<span class="pick-odds">' + fmtOdds(odds) + '</span></button>';
  }
  function syncPickButtons() {
    var btns = document.querySelectorAll('.pick');
    for (var i = 0; i < btns.length; i++) {
      var on = hasLeg(btns[i].getAttribute('data-key'), btns[i].getAttribute('data-side'));
      btns[i].setAttribute('aria-pressed', on ? 'true' : 'false');
    }
  }

  /* ---------- game card ---------- */
  function teamRow(g, side) {
    var t = g[side] || {}, m = g.markets || {}, sp = m.spread, ml = m.moneyline, tot = m.total;
    var final = g.final && isNum(g.final[side]) ? '<span class="score">' + g.final[side] + '</span>' : '';
    var spCell = sp && sp[side] && isNum(sp[side].line)
      ? pickBtn(g, 'spread', side, fmtLine(sp[side].line), sp[side].odds, (t.short || t.abbr) + ' ' + fmtLine(sp[side].line) + ' spread') : na();
    var mlCell = ml && isNum(ml[side]) ? pickBtn(g, 'moneyline', side, '', ml[side], (t.short || t.abbr) + ' to win') : na();
    var ou = side === 'away' ? 'over' : 'under';
    var totCell = tot && isNum(tot.line)
      ? pickBtn(g, 'total', ou, (ou === 'over' ? 'O ' : 'U ') + tot.line, tot[ou], (ou === 'over' ? 'Over ' : 'Under ') + tot.line + ' points, ' + g.away.abbr + ' at ' + g.home.abbr) : na();
    return '<tr><th scope="row"><span class="team">' + badge(t) + '<span class="team-name"><span class="tn-full">' + esc(t.short || t.name || t.abbr) + '</span>' +
      '<span class="tn-abbr">' + esc(t.abbr) + '</span><span class="rec">' + esc(t.record || '') + (side === 'home' ? ' · home' : '') + '</span></span>' + final + '</span></th>' +
      '<td>' + spCell + '</td><td>' + mlCell + '</td><td>' + totCell + '</td></tr>';
  }

  function bestIndex(rows, score) {
    // rows: array of values or null; score(v) -> [primary, secondary]; returns Set of best indexes
    var best = null, idx = [];
    rows.forEach(function (v, i) {
      if (v == null) return; var s = score(v); if (s == null) return;
      if (best == null || s[0] > best[0] || (s[0] === best[0] && s[1] > best[1])) { best = s; idx = [i]; }
      else if (s[0] === best[0] && s[1] === best[1]) idx.push(i);
    });
    return idx;
  }
  function bookTable(title, books, cols) {
    // cols: [{head, get(book)->{text, score}}]
    var cells = cols.map(function (c) { return books.map(function (b) { return c.get(b); }); });
    var bests = cells.map(function (col) { return bestIndex(col, function (v) { return v.score; }); });
    var h = '<div class="tbl-wrap"><table class="books"><caption>' + esc(title) + '</caption><thead><tr><th scope="col">Sportsbook</th>' +
      cols.map(function (c) { return '<th scope="col">' + esc(c.head) + '</th>'; }).join('') + '</tr></thead><tbody>';
    books.forEach(function (b, i) {
      h += '<tr><th scope="row">' + esc(b.book) + '</th>' + cols.map(function (c, ci) {
        var v = cells[ci][i];
        if (!v) return '<td>' + na('N/A') + '</td>';
        var isBest = bests[ci].indexOf(i) >= 0;
        return '<td class="' + (isBest ? 'best' : '') + '">' + v.text + (isBest ? ' <span class="star" title="Best price">★<span class="sr"> best price</span></span>' : '') + '</td>';
      }).join('') + '</tr>';
    });
    return h + '</tbody></table></div>';
  }
  function booksBlock(g) {
    var books = g.books;
    if (!books || !books.length) return '<h4>Best price by sportsbook</h4><p>' + na('Not available for this game yet.') + '</p>';
    var a = g.away.abbr, h = g.home.abbr;
    function sp(side) { return function (b) { var s = b.spread && b.spread[side]; if (!s || !isNum(s.line)) return null;
      return { text: '<b>' + fmtLine(s.line) + '</b> <span class="px">' + (fmtOdds(s.odds) || '') + '</span>', score: [s.line, isNum(s.odds) ? toDecimal(s.odds) : 0] }; }; }
    function ml(side) { return function (b) { var o = b.moneyline && b.moneyline[side]; if (!isNum(o)) return null; return { text: '<b>' + fmtOdds(o) + '</b>', score: [toDecimal(o), 0] }; }; }
    function tot(side) { return function (b) { var t = b.total; if (!t || !isNum(t.line)) return null;
      return { text: '<b>' + t.line + '</b> <span class="px">' + (fmtOdds(t[side]) || '') + '</span>', score: [side === 'over' ? -t.line : t.line, isNum(t[side]) ? toDecimal(t[side]) : 0] }; }; }
    return '<h4>Best price by sportsbook</h4><p class="expl">The same bet can pay a little more at one sportsbook than another. ★ marks the best number for each side.</p>' +
      '<div class="book-grid">' +
      bookTable('Spread', books, [{ head: a, get: sp('away') }, { head: h, get: sp('home') }]) +
      bookTable('To win (moneyline)', books, [{ head: a, get: ml('away') }, { head: h, get: ml('home') }]) +
      bookTable('Total points', books, [{ head: 'Over', get: tot('over') }, { head: 'Under', get: tot('under') }]) + '</div>';
  }

  function kv(label, value) { return '<div class="kv"><span class="k">' + label + '</span><span class="v">' + value + '</span></div>'; }
  function firstHalfBlock(g) {
    var fh = (g.markets || {}).first_half, a = esc(g.away.abbr), h = esc(g.home.abbr);
    var out = '<h4>First-half lines</h4><p class="expl">Same bets, but only the score at halftime counts.</p>';
    if (!fh) return out + '<p>' + na() + '</p>';
    var s = fh.spread, m = fh.moneyline, t = fh.total;
    out += '<div class="kvs">';
    out += kv('Spread', s && s.away && isNum(s.away.line) ? a + ' <b>' + fmtLine(s.away.line) + '</b> <span class="px">' + (fmtOdds(s.away.odds) || '') + '</span> &nbsp;·&nbsp; ' + h + ' <b>' + fmtLine(s.home.line) + '</b> <span class="px">' + (fmtOdds(s.home.odds) || '') + '</span>' : na());
    out += kv('To win the half', m && isNum(m.away) ? a + ' <b>' + fmtOdds(m.away) + '</b> &nbsp;·&nbsp; ' + h + ' <b>' + fmtOdds(m.home) + '</b>' : na());
    out += kv('Total points', t && isNum(t.line) ? 'Over <b>' + t.line + '</b> <span class="px">' + (fmtOdds(t.over) || '') + '</span> &nbsp;·&nbsp; Under <b>' + t.line + '</b> <span class="px">' + (fmtOdds(t.under) || '') + '</span>' : na());
    return out + '</div>' + bookNote((s || m || t || {}).book);
  }
  function bookNote(b) { return b ? '<p class="src">Prices from ' + esc(b) + '.</p>' : ''; }
  function teamTotalsBlock(g) {
    var tt = (g.markets || {}).team_totals;
    var out = '<h4>Team totals</h4><p class="expl">Over/under on points scored by one team only.</p>';
    if (!tt) return out + '<p>' + na() + '</p>';
    out += '<div class="kvs">';
    ['away', 'home'].forEach(function (side) {
      var x = tt[side];
      out += kv(esc(g[side].short || g[side].abbr), x && isNum(x.line) ? 'Over <b>' + x.line + '</b> <span class="px">' + (fmtOdds(x.over) || '') + '</span> &nbsp;·&nbsp; Under <b>' + x.line + '</b> <span class="px">' + (fmtOdds(x.under) || '') + '</span>' : na());
    });
    return out + '</div>' + bookNote(tt.book);
  }
  function propsBlock(g) {
    var props = (g.markets || {}).props;
    var out = '<h4>Popular player props</h4><p class="expl">Bets on one player\'s numbers. "Over 233.5" wins if he gets 234 or more.</p>';
    if (!props || !props.length) return out + '<p>' + na('Not available for this game yet.') + '</p>';
    var groups = [['pass_yds', 'Passing yards'], ['rush_yds', 'Rushing yards'], ['rec_yds', 'Receiving yards'], ['anytime_td', 'To score a touchdown (any time)']];
    var booksUsed = {};
    out += '<div class="prop-groups">';
    groups.forEach(function (gr) {
      var rows = props.filter(function (p) { return p && p.type === gr[0]; });
      out += '<div class="prop-group"><h5>' + gr[1] + '</h5>';
      if (!rows.length) { out += '<p>' + na() + '</p></div>'; return; }
      out += '<ul class="props">';
      rows.forEach(function (p) {
        if (p.book) booksUsed[p.book] = 1;
        var right = p.type === 'anytime_td'
          ? (isNum(p.odds) ? '<b>' + fmtOdds(p.odds) + '</b>' : na('N/A'))
          : (isNum(p.line) ? '<b>' + p.line + '</b> <span class="px">Over ' + (fmtOdds(p.over) || 'N/A') + ' · Under ' + (fmtOdds(p.under) || 'N/A') + '</span>' : na('N/A'));
        out += '<li><span class="pl">' + esc(p.player) + ' <span class="pl-team">' + esc(p.team || '') + '</span></span><span class="pv">' + right + '</span></li>';
      });
      out += '</ul></div>';
    });
    return out + '</div>' + bookNote(Object.keys(booksUsed).join(' and '));
  }
  function moveBlock(g) {
    var op = g.line_open, m = g.markets || {};
    var out = '<h4>Line movement: open vs. now</h4><p class="expl">Where the numbers started and where they are today.</p>';
    if (!op) return out + '<p>' + na() + '</p>';
    function fav(sp) {
      if (!sp || !sp.home || !isNum(sp.home.line)) return null;
      var hl = sp.home.line; if (hl === 0) return 'Pick\'em';
      return esc(hl < 0 ? g.home.abbr : g.away.abbr) + ' ' + fmtLine(-Math.abs(hl));
    }
    function row(label, o, n) { return '<tr><th scope="row">' + label + '</th><td>' + (o || na('N/A')) + '</td><td><b>' + (n || na('N/A')) + '</b></td></tr>'; }
    function mlTxt(x) { return x && isNum(x.away) && isNum(x.home) ? esc(g.away.abbr) + ' ' + fmtOdds(x.away) + '<br>' + esc(g.home.abbr) + ' ' + fmtOdds(x.home) : null; }
    out += '<div class="tbl-wrap"><table class="move"><thead><tr><th scope="col"></th><th scope="col">Open</th><th scope="col">Now</th></tr></thead><tbody>' +
      row('Spread', fav(op.spread), fav(m.spread)) +
      row('Total', op.total && fmtNum(op.total.line), m.total && fmtNum(m.total.line)) +
      row('To win', mlTxt(op.moneyline), mlTxt(m.moneyline)) + '</tbody></table></div>';
    return out;
  }
  function splitBar(label, aName, aPct, hName, hPct) {
    if (!isNum(aPct) || !isNum(hPct)) return kv(label, na());
    return '<div class="split"><div class="split-label">' + label + '</div><div class="split-bar" role="img" aria-label="' + esc(label + ': ' + aName + ' ' + aPct + ' percent, ' + hName + ' ' + hPct + ' percent') + '">' +
      '<span class="seg a" style="flex:' + Math.max(aPct, 30) + '">' + esc(aName) + ' ' + aPct + '%</span>' +
      '<span class="seg h" style="flex:' + Math.max(hPct, 30) + '">' + esc(hName) + ' ' + hPct + '%</span></div></div>';
  }
  function publicBlock(g) {
    var pb = g.public_betting;
    var out = '<h4>Where the public is betting</h4><p class="expl">"Bets" is the share of tickets. "Money" is the share of dollars. Money much higher than bets means bigger bettors are on that side.</p>';
    if (!pb) return out + '<p>' + na() + '</p>';
    var a = g.away.abbr, h = g.home.abbr, s = pb.spread, t = pb.total;
    if (s) { out += splitBar('Spread: bets', a, s.away_tickets, h, s.home_tickets) + splitBar('Spread: money', a, s.away_money, h, s.home_money); }
    else out += kv('Spread', na());
    if (t) { out += splitBar('Total: bets', 'Over', t.over_tickets, 'Under', t.under_tickets) + splitBar('Total: money', 'Over', t.over_money, 'Under', t.under_money); }
    if (pb.source) out += '<p class="src">' + esc(pb.source) + (isNum(pb.sample_bets) ? ', about ' + pb.sample_bets.toLocaleString('en-US') + ' bets. A sample, not the whole market.' : '.') + '</p>';
    return out;
  }
  function predictorBlock(g) {
    var p = g.predictor;
    if (!p || !isNum(p.away_pct) || !isNum(p.home_pct)) return '';
    return '<h4>Computer projection</h4><p class="expl">' + esc(p.source || 'Model') + ' chance to win the game. One model, not a guarantee.</p>' +
      splitBar('Win chance', g.away.abbr, Math.round(p.away_pct), g.home.abbr, Math.round(p.home_pct));
  }
  function newsFor(gid) {
    return state.news.filter(function (n) { return n.game_id === gid; }).sort(function (x, y) {
      var px = NEWS_PRIORITY.indexOf(x.type), py = NEWS_PRIORITY.indexOf(y.type);
      if (px !== py) return (px < 0 ? 99 : px) - (py < 0 ? 99 : py);
      return new Date(y.published_at) - new Date(x.published_at);
    });
  }
  function tag(type) { return '<span class="tag ' + (NEWS_CLASS[type] || 'other') + '">' + esc(type || 'Other') + '</span>'; }

  function card(g) {
    var m = g.markets || {};
    var statusTxt = g.status === 'final' ? '<span class="chip final">Final</span>' : g.status === 'in_progress' ? '<span class="chip live">In progress</span>' : '';
    var where = [g.venue, g.city].filter(Boolean).map(esc).join(', ');
    var wxIcon = g.indoor ? '🏟️' : '🌤️';
    var wx = g.weather && g.weather.summary ? esc(g.weather.summary) : (g.indoor ? 'Indoors.' : 'Outdoors. Forecast not available.');
    var kn = newsFor(g.id), knHtml = '';
    if (kn.length) {
      knHtml = '<div class="keynews"><div class="keynews-h">Key news</div><ul>' + kn.slice(0, 3).map(function (n) {
        return '<li>' + tag(n.type) + ' <span>' + esc(n.headline) + '</span></li>';
      }).join('') + '</ul>' + (kn.length > 3 ? '<a class="more-link" href="#news" data-newsgame="' + esc(g.id) + '">See all ' + kn.length + ' news items for this game</a>' : '') + '</div>';
    }
    var book = (m.spread && m.spread.book) || (m.moneyline && m.moneyline.book) || (m.total && m.total.book);
    return '<article class="card" id="g-' + esc(g.id) + '" data-slot="' + esc(g.slot || '') + '" style="--away:' + esc(g.away.color || '#334155') + ';--home:' + esc(g.home.color || '#334155') + '">' +
      '<div class="card-stripe" aria-hidden="true"></div>' +
      '<header class="card-head"><div class="when"><span class="day">' + esc(ptDate(g.kickoff_iso)) + '</span><span class="time">' + esc(ptTime(g.kickoff_iso)) + '</span></div>' +
      '<div class="chips">' + statusTxt + (g.tv ? '<span class="chip tv">📺 ' + esc(g.tv) + '</span>' : '<span class="chip">TV: not listed</span>') + '</div></header>' +
      '<h3 class="matchup">' + esc(g.away.name || g.away.abbr) + ' <span class="at">at</span> ' + esc(g.home.name || g.home.abbr) + '</h3>' +
      '<div class="tbl-wrap"><table class="board"><thead><tr><th scope="col"><span class="sr">Team</span></th><th scope="col">Spread</th><th scope="col">To win</th><th scope="col">Total</th></tr></thead><tbody>' +
      teamRow(g, 'away') + teamRow(g, 'home') + '</tbody></table></div>' +
      (book ? '<p class="src board-src">Main lines from ' + esc(book) + '.</p>' : '') +
      '<p class="venue"><span aria-hidden="true">📍</span> ' + (where || na('Venue not listed')) + '</p>' +
      '<p class="venue"><span aria-hidden="true">' + wxIcon + '</span> ' + wx + '</p>' +
      knHtml +
      '<details class="more"><summary><span class="sum-closed">Show more bets and best prices</span><span class="sum-open">Hide extra bets</span></summary><div class="more-body">' +
      booksBlock(g) + '<div class="two-col"><div>' + firstHalfBlock(g) + '</div><div>' + teamTotalsBlock(g) + '</div></div>' + propsBlock(g) +
      '<div class="two-col"><div>' + moveBlock(g) + '</div><div>' + publicBlock(g) + predictorBlock(g) + '</div></div>' +
      (g.espn_url ? '<p class="src"><a href="' + esc(g.espn_url) + '" target="_blank" rel="noopener">Game page on ESPN</a></p>' : '') +
      '</div></details></article>';
  }

  /* ---------- games + filters ---------- */
  function renderFilters() {
    var counts = {};
    state.games.forEach(function (g) { counts[g.slot] = (counts[g.slot] || 0) + 1; });
    var slots = Object.keys(counts).sort(function (a, b) { return (SLOT_ORDER.indexOf(a) + 99) % 99 - (SLOT_ORDER.indexOf(b) + 99) % 99; });
    var h = '<button type="button" class="fbtn" data-slot="all" aria-pressed="true">All games <span class="count">' + state.games.length + '</span></button>';
    slots.forEach(function (s) {
      h += '<button type="button" class="fbtn" data-slot="' + esc(s) + '" aria-pressed="false">' + esc(SLOT_LABEL[s] || s) + ' <span class="count">' + counts[s] + '</span></button>';
    });
    $('filters').innerHTML = h;
  }
  function applySlot() {
    var cards = document.querySelectorAll('.card');
    for (var i = 0; i < cards.length; i++) cards[i].hidden = !(state.slot === 'all' || cards[i].getAttribute('data-slot') === state.slot);
    var b = document.querySelectorAll('#filters .fbtn');
    for (var j = 0; j < b.length; j++) b[j].setAttribute('aria-pressed', b[j].getAttribute('data-slot') === state.slot ? 'true' : 'false');
  }
  function renderGames() {
    $('cards').innerHTML = state.games.length ? state.games.map(card).join('') : '<p class="notice">No games are listed right now. Please check back soon.</p>';
    applySlot(); syncPickButtons();
  }

  /* ---------- parlays, calculator, teasers ---------- */
  function payoutLine(stake, dec) { return '<div class="pay"><span>Bet ' + money(stake).replace('.00', '') + '</span><span>win <b>' + money(stake * (dec - 1)) + '</b></span></div>'; }
  function gameLabel(gid) { var g = state.byId[gid]; return g ? g.away.abbr + ' at ' + g.home.abbr : ''; }
  function renderParlays(parlays) {
    if (!parlays || !parlays.length) { $('parlaylist').innerHTML = '<p>' + na('No parlay ideas available right now.') + '</p>'; return; }
    $('parlaylist').innerHTML = parlays.map(function (p, pi) {
      var legs = (p.legs || []).filter(Boolean), c = combine(legs.map(function (l) { return l.odds; }));
      var h = '<article class="parlay ' + esc(p.id || '') + '"><div class="parlay-label">' + esc(p.label || 'Parlay') + '</div><h3>' + esc(p.title || '') + '</h3><ol class="legs">';
      legs.forEach(function (l) {
        h += '<li><span class="leg-pick">' + esc(l.pick || '') + '<span class="leg-game">' + esc(gameLabel(l.game_id)) + (l.book ? ' · ' + esc(l.book) : '') + '</span></span><span class="leg-odds">' + (fmtOdds(l.odds) || na('N/A')) + '</span></li>';
      });
      h += '</ol>';
      if (c && c.american != null) {
        h += '<div class="combined"><span>Combined odds</span><b>' + fmtOdds(c.american) + '</b></div>' + payoutLine(10, c.decimal) + payoutLine(100, c.decimal);
      } else h += '<p>' + na('Combined odds not available.') + '</p>';
      if (p.why) h += '<p class="why"><b>Why:</b> ' + esc(p.why) + '</p>';
      if (p.risk) h += '<p class="why risk"><b>Risk:</b> ' + esc(p.risk) + '</p>';
      h += '<button type="button" class="btn" data-loadparlay="' + pi + '">Put these picks in the calculator</button></article>';
      return h;
    }).join('');
    $('parlaylist').addEventListener('click', function (e) {
      var b = e.target.closest('[data-loadparlay]'); if (!b) return;
      var p = parlays[+b.getAttribute('data-loadparlay')];
      state.legs = (p.legs || []).filter(function (l) { return l && isNum(l.odds); }).map(function (l, i) {
        return { game_id: l.game_id, market: l.market || 'pick' + i, side: l.side || '', odds: l.odds, label: l.pick };
      });
      renderCalc(); syncPickButtons(); $('calc').scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  }
  function renderTeasers(teasers) {
    if (!teasers || !teasers.length) { $('teaserlist').innerHTML = '<p>' + na('No teaser options available right now.') + '</p>'; return; }
    $('teaserlist').innerHTML = teasers.map(function (t) {
      var pts = isNum(t.points) ? t.points : 6;
      var h = '<article class="parlay teaser"><div class="parlay-label">' + pts + '-point teaser</div><h3>' + esc(t.label || '') + '</h3><ol class="legs">';
      (t.legs || []).forEach(function (l) {
        if (!l || !isNum(l.line)) return;
        var adj = l.line + pts;
        h += '<li><span class="leg-pick">' + esc(l.team || '') + ' <b>' + fmtLine(adj) + '</b><span class="leg-game">' + esc(gameLabel(l.game_id)) + ' · was ' + fmtLine(l.line) + (l.book ? ' at ' + esc(l.book) : '') + '</span></span></li>';
      });
      h += '</ol><div class="combined"><span>Typical price</span><b>' + (isNum(t.price) ? fmtOdds(t.price) : '<span class="na">' + esc(t.price_note || 'Price varies by book') + '</span>') + '</b></div>';
      if (t.why) h += '<p class="why"><b>Why:</b> ' + esc(t.why) + '</p>';
      return h + '</article>';
    }).join('');
  }
  function renderCalc() {
    var legs = state.legs, h = '';
    if (!legs.length) h = '<p class="calc-empty">No picks yet. Tap a price on any game card, or add odds below.</p>';
    else {
      h = '<ol class="legs">';
      legs.forEach(function (l, i) {
        h += '<li><span class="leg-pick">' + esc(l.label || 'Your pick') + (l.game_id ? '<span class="leg-game">' + esc(gameLabel(l.game_id)) + '</span>' : '') + '</span><span class="leg-odds">' + fmtOdds(l.odds) +
          '</span><button type="button" class="remove" data-remove="' + i + '" aria-label="Remove ' + esc(l.label || 'pick') + '">✕</button></li>';
      });
      h += '</ol>';
    }
    $('calclegs').innerHTML = h;
    var stake = parseFloat($('stake').value), res = '';
    var c = legs.length ? combine(legs.map(function (l) { return l.odds; })) : null;
    if (!legs.length) res = '';
    else if (!c || c.american == null) res = '<p>' + na('Could not work out the odds.') + '</p>';
    else {
      res = '<div class="combined big"><span>' + (legs.length === 1 ? 'Single bet odds' : legs.length + '-pick parlay odds') + '</span><b>' + fmtOdds(c.american) + '</b></div>';
      if (isNum(stake) && stake > 0) {
        res += '<div class="result-grid"><div><span>You bet</span><b>' + money(stake) + '</b></div><div><span>You could win</span><b class="win">' + money(stake * (c.decimal - 1)) + '</b></div><div><span>Total back</span><b>' + money(stake * c.decimal) + '</b></div></div>';
      } else res += '<p class="field-error">Enter an amount to bet to see the payout.</p>';
      if (legs.length > 1) res += '<p class="src">Every pick must win. Sportsbooks may not allow some picks from the same game together.</p>';
    }
    $('calcresult').innerHTML = res;
    var bar = $('slipbar');
    if (legs.length && c && c.american != null) { bar.hidden = false; bar.innerHTML = '<span>' + legs.length + (legs.length === 1 ? ' pick' : ' picks') + ' · <b>' + fmtOdds(c.american) + '</b></span><span class="slip-go">Open calculator ›</span>'; document.body.classList.add('has-slip'); }
    else { bar.hidden = true; document.body.classList.remove('has-slip'); }
  }

  /* ---------- news ---------- */
  function renderNewsFilters() {
    var types = {};
    state.news.forEach(function (n) { types[n.type || 'Other'] = (types[n.type || 'Other'] || 0) + 1; });
    var order = ['Injury', 'QB status', 'Weather', 'Line move', 'Public vs sharp money', 'Other'].filter(function (t) { return types[t]; });
    Object.keys(types).forEach(function (t) { if (order.indexOf(t) < 0) order.push(t); });
    var h = '<button type="button" class="fbtn" data-type="all" aria-pressed="true">All news <span class="count">' + state.news.length + '</span></button>';
    order.forEach(function (t) { h += '<button type="button" class="fbtn" data-type="' + esc(t) + '" aria-pressed="false">' + esc(t) + ' <span class="count">' + types[t] + '</span></button>'; });
    $('newsfilters').innerHTML = h;
    var sel = $('newsgame'), o = '<option value="">All games</option>';
    state.games.forEach(function (g) { o += '<option value="' + esc(g.id) + '">' + esc((g.away.short || g.away.abbr) + ' at ' + (g.home.short || g.home.abbr)) + '</option>'; });
    sel.innerHTML = o + '<option value="league">League-wide</option>';
  }
  function renderNews() {
    var list = state.news.filter(function (n) {
      return (state.newsType === 'all' || (n.type || 'Other') === state.newsType) && (!state.newsGame || n.game_id === state.newsGame);
    });
    var shown = list.slice(0, state.newsShown);
    $('newslist').innerHTML = shown.length ? shown.map(function (n) {
      var g = state.byId[n.game_id];
      var gl = g ? '<a class="news-game-link" href="#g-' + esc(g.id) + '">' + esc(g.away.abbr + ' at ' + g.home.abbr) + '</a>' : '<span class="news-game-link">League</span>';
      var safeUrl = /^https?:\/\//.test(n.source_url || '') ? n.source_url : null;
      return '<article class="newsitem"><div class="news-meta">' + tag(n.type) + gl + '<time datetime="' + esc(n.published_at) + '">' + esc(ptDate(n.published_at) + ', ' + ptTime(n.published_at)) + '</time></div>' +
        '<h3>' + esc(n.headline) + '</h3><p>' + esc(n.summary || '') + '</p>' +
        (safeUrl ? '<p class="src">Source: <a href="' + esc(safeUrl) + '" target="_blank" rel="noopener">' + esc(n.source_name || 'link') + '</a></p>' : (n.source_name ? '<p class="src">Source: ' + esc(n.source_name) + '</p>' : '')) + '</article>';
    }).join('') : '<p class="notice">No news items match. Try "All news".</p>';
    $('newsmore').hidden = list.length <= state.newsShown;
    if (!$('newsmore').hidden) $('newsmore').textContent = 'Show more news (' + (list.length - state.newsShown) + ' more)';
    var b = document.querySelectorAll('#newsfilters .fbtn');
    for (var j = 0; j < b.length; j++) b[j].setAttribute('aria-pressed', b[j].getAttribute('data-type') === state.newsType ? 'true' : 'false');
    $('newsgame').value = state.newsGame;
  }

  /* ---------- events ---------- */
  function wire() {
    $('filters').addEventListener('click', function (e) { var b = e.target.closest('.fbtn'); if (!b) return; state.slot = b.getAttribute('data-slot'); applySlot(); });
    $('newsfilters').addEventListener('click', function (e) { var b = e.target.closest('.fbtn'); if (!b) return; state.newsType = b.getAttribute('data-type'); state.newsShown = 12; renderNews(); });
    $('newsgame').addEventListener('change', function () { state.newsGame = this.value; state.newsShown = 12; renderNews(); });
    $('newsmore').addEventListener('click', function () { state.newsShown += 12; renderNews(); });
    $('cards').addEventListener('click', function (e) {
      var p = e.target.closest('.pick');
      if (p) { try { toggleLeg(JSON.parse(p.getAttribute('data-leg'))); } catch (err) { /* ignore */ } return; }
      var l = e.target.closest('[data-newsgame]');
      if (l) { state.newsGame = l.getAttribute('data-newsgame'); state.newsType = 'all'; state.newsShown = 50; renderNews(); }
    });
    $('newslist').addEventListener('click', function (e) {
      var a = e.target.closest('.news-game-link[href]'); if (!a) return;
      var id = a.getAttribute('href').slice(1), el = document.getElementById(id);
      if (el && el.hidden) { state.slot = 'all'; applySlot(); }
    });
    $('calclegs').addEventListener('click', function (e) { var b = e.target.closest('[data-remove]'); if (!b) return; state.legs.splice(+b.getAttribute('data-remove'), 1); renderCalc(); syncPickButtons(); });
    $('calcclear').addEventListener('click', function () { state.legs = []; renderCalc(); syncPickButtons(); });
    $('stake').addEventListener('input', renderCalc);
    document.querySelectorAll('[data-stake]').forEach(function (b) { b.addEventListener('click', function () { $('stake').value = b.getAttribute('data-stake'); renderCalc(); }); });
    var uid = 0;
    function addManual() {
      var raw = $('manualodds').value.trim().replace('−', '-'), err = $('manualerr');
      if (!/^[+-]?\d{3,5}$/.test(raw) || Math.abs(parseInt(raw, 10)) < 100) { err.textContent = 'Please type odds like -110 or +150 (a plus or minus sign and at least three digits).'; return; }
      err.textContent = '';
      var o = parseInt(raw, 10);
      state.legs.push({ uid: ++uid, odds: o, label: 'Your pick' }); $('manualodds').value = ''; renderCalc();
    }
    $('manualadd').addEventListener('click', addManual);
    $('manualodds').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); addManual(); } });
  }

  /* ---------- load ---------- */
  function getJSON(path) {
    return fetch(path + '?t=' + Date.now(), { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error(path + ' returned ' + r.status); return r.json(); });
  }
  function showError(msg) { var e = $('loaderror'); e.hidden = false; e.textContent = msg; }

  wire();
  Promise.all([getJSON('data/odds.json'), getJSON('data/news.json').catch(function () { return { items: [] }; })]).then(function (res) {
    var odds = res[0] || {}, meta = odds.meta || {};
    state.games = (odds.games || []).filter(function (g) { return g && g.id && g.away && g.home; })
      .sort(function (a, b) { return new Date(a.kickoff_iso) - new Date(b.kickoff_iso); });
    state.games.forEach(function (g) { state.byId[g.id] = g; });
    state.news = ((res[1] || {}).items || []).filter(function (n) { return n && n.headline; })
      .sort(function (a, b) { return new Date(b.published_at) - new Date(a.published_at); });

    $('updated').textContent = meta.updated_at_pt || (meta.updated_at ? ptDate(meta.updated_at) + ', ' + ptTime(meta.updated_at) : 'time not available');
    var range = meta.week_start && meta.week_end ? ptDate(meta.week_start + 'T12:00:00-08:00') + ' to ' + ptDate(meta.week_end + 'T12:00:00-08:00') : '';
    $('weekline').textContent = [meta.week_label, range].filter(Boolean).join(' · ') || "This week's lines in plain English";
    $('games-lede').innerHTML = esc(state.games.length + ' games this week. All kickoff times are Pacific.') +
      (meta.byes && meta.byes.length ? ' ' + esc('On bye: ' + meta.byes.join(' and ') + '.') : '') +
      (meta.primary_book ? ' ' + esc('Main lines are from ' + meta.primary_book + '; open a game to compare other sportsbooks.') : '');
    renderFilters(); renderGames(); renderParlays(odds.parlays); renderTeasers(odds.teasers); renderCalc(); renderNewsFilters(); renderNews();
    $('sourcelist').innerHTML = (meta.sources || []).map(function (s) {
      var ok = /^https?:\/\//.test(s.url || '');
      return '<li>' + (ok ? '<a href="' + esc(s.url) + '" target="_blank" rel="noopener">' + esc(s.name) + '</a>' : '<b>' + esc(s.name) + '</b>') + (s.what ? '<span>' + esc(s.what) + '</span>' : '') + '</li>';
    }).join('') || '<li>' + na('Source list not available.') + '</li>';
    if (location.hash) { var t = document.getElementById(location.hash.slice(1)); if (t) t.scrollIntoView(); }
  }).catch(function (err) {
    $('updated').textContent = 'could not load';
    $('games-lede').textContent = '';
    showError('Sorry, the odds could not be loaded right now. Please refresh the page in a minute. (' + err.message + ')');
  });
})();
