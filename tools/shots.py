#!/usr/bin/env python3
"""Render screenshots of the local site with Playwright. Usage: python3 tools/shots.py [base_url]"""
import sys, os
from playwright.sync_api import sync_playwright
base = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8765/'
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'screenshots'); os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--headless=new'])
    for name, w, h in (('desktop', 1440, 2400), ('phone', 390, 844)):
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1 if name == 'desktop' else 2, is_mobile=(name == 'phone'))
        pg = ctx.new_page(); errs = []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(base, wait_until='networkidle'); pg.wait_for_selector('.card'); pg.wait_for_timeout(800)
        sw = pg.evaluate('document.documentElement.scrollWidth'); cw = pg.evaluate('document.documentElement.clientWidth')
        logos = pg.evaluate("[document.querySelectorAll('.badge.has-logo').length, document.querySelectorAll('.badge').length]")
        print(name, 'scrollWidth', sw, 'clientWidth', cw, 'H-SCROLL!' if sw > cw else 'ok', 'logos', logos, 'errors', errs)
        pg.screenshot(path=f'{out}/{name}.png')
        # open first card details + add two picks
        pg.click('.card details.more summary'); pg.click('.card .pick >> nth=0'); pg.click('.card:nth-child(2) .pick >> nth=1')
        pg.wait_for_timeout(300)
        sw = pg.evaluate('document.documentElement.scrollWidth')
        print(name, 'after expand scrollWidth', sw, 'H-SCROLL!' if sw > cw else 'ok')
        wide = pg.evaluate("Array.from(document.querySelectorAll('main *')).filter(e=>e.getBoundingClientRect().right>document.documentElement.clientWidth+1).slice(0,8).map(e=>e.tagName+'.'+e.className)")
        print(name, 'overflowing elements', wide)
        pg.locator('.card').first.screenshot(path=f'{out}/{name}_card_open.png')
        pg.locator('#parlays').screenshot(path=f'{out}/{name}_parlays.png' if name == 'phone' else f'{out}/parlays.png')
        pg.locator('#news').screenshot(path=f'{out}/{name}_news.png' if name == 'phone' else f'{out}/news.png')
        pg.locator('#howto').screenshot(path=f'{out}/{name}_howto.png')
        if name == 'phone':
            for sel, fn in (('#parlays', 'phone_view_parlays'), ('.card:nth-child(3)', 'phone_view_card'), ('#calc', 'phone_view_calc')):
                pg.evaluate("s => document.querySelector(s).scrollIntoView({behavior: 'instant'})", sel); pg.wait_for_timeout(900)
                pg.screenshot(path=f'{out}/{fn}.png')
        ctx.close()
    b.close()
