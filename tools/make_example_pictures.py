#!/usr/bin/env python3
"""Redraws the two hero examples in guide-builder/shared (an invented game). Needs Playwright with Chrome."""
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / 'guide-builder'

LOGO = '''<svg viewBox="0 0 440 150" role="img" aria-label="Lanterns of Vell"><g fill="#fdf1dc" font-family="Georgia,serif" text-anchor="middle"><text x="220" y="70" font-size="60" letter-spacing="7">LANTERNS</text><text x="220" y="128" font-size="38" letter-spacing="15">OF VELL</text></g><path d="M20 92h95M325 92h95" stroke="#e6b770" stroke-width="2"/><circle cx="122" cy="92" r="4" fill="#e6b770"/><circle cx="318" cy="92" r="4" fill="#e6b770"/></svg>'''
ART = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 300" preserveAspectRatio="xMaxYMid slice" style="position:absolute;inset:0;width:100%;height:100%"><defs><linearGradient id="k" x2="0" y2="1"><stop stop-color="#16243b"/><stop offset=".62" stop-color="#6b4358"/><stop offset="1" stop-color="#d9875d"/></linearGradient><radialGradient id="g"><stop stop-color="#ffe3a3"/><stop offset=".35" stop-color="#ffc062" stop-opacity=".55"/><stop offset="1" stop-color="#ffc062" stop-opacity="0"/></radialGradient></defs><rect width="1000" height="300" fill="url(#k)"/><circle cx="860" cy="70" r="30" fill="#f6dfc0" opacity=".85"/><path d="M380 230 520 120l70 62 90-96 96 104 80-60 144 110v60H380z" fill="#3a3350"/><path d="M0 252q250-46 480-10t520-22v80H0z" fill="#1b1c2c"/><circle cx="716" cy="196" r="92" fill="url(#g)"/><path d="M690 262v-34q0-26 16-34v-9a13 13 0 1 1 26 0v9q17 9 17 34v34z" fill="#0e101b"/><path d="M746 205l26-14" stroke="#0e101b" stroke-width="6"/><path d="M772 176v13M762 190h20l-3 26h-14z" stroke="#0e101b" stroke-width="3" fill="#ffd98a"/><g fill="#ffcf7d"><circle cx="560" cy="222" r="4"/><circle cx="610" cy="238" r="3"/><circle cx="870" cy="226" r="4"/><circle cx="925" cy="243" r="3"/></g></svg>'''

def pictures():
    from playwright.sync_api import sync_playwright
    page_html = (KIT / 'hero-reference.html').read_text(encoding='utf-8')
    page_html = re.sub(r'(<div class="hero-art"[^>]*>)', lambda m: m.group(1) + ART, page_html, count=1)
    page_html = re.sub(r'(<div class="hero-logo"[^>]*>).*?</svg>', lambda m: m.group(1) + LOGO, page_html, count=1, flags=re.S)
    page_html = re.sub(r'(<[^>]*class="crumb"[^>]*>).*?</b>', lambda m: m.group(1) + 'Lanterns of Vell / <b>Main story</b>', page_html, count=1, flags=re.S)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1040, 'height': 420}); page.set_content(page_html)
        clip = {'x': 16, 'y': 0, 'width': 1008, 'height': 385}
        page.screenshot(path=str(KIT / 'Hero Example 2.png'), clip=clip)
        page.evaluate("""() => { const h = document.querySelector('.hero');
          h.insertAdjacentHTML('beforeend', '<div style="position:absolute;left:42px;top:34px;color:#fff;font-size:11px;font-weight:700;letter-spacing:.2em">✦ LAMPS / HILLS / SECRETS</div><div style="position:absolute;left:42px;bottom:34px;color:#fff;font-weight:600">Custom Achievements Walkthrough</div>') }""")
        page.screenshot(path=str(KIT / 'Hero Example 1.png'), clip=clip); browser.close()

if __name__ == '__main__': pictures()
