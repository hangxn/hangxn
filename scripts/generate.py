#!/usr/bin/env python3
"""Generate GitHub-safe SVG images and their profile README."""

import argparse
from datetime import date, timedelta
from html import escape
import json
import math
import os
from pathlib import Path
import random
import re
import textwrap
import unicodedata
from urllib.parse import urlsplit
from xml.etree import ElementTree

from github_data import contribution_window, fetch_profile
from pixel_font import GLYPHS


ROOT = Path(__file__).resolve().parents[1]
WIDTH = 900
DARK = {'bg': '#0D1117', 'card': '#111111', 'line': '#292B30', 'ink': '#F0F6FC',
        'muted': '#8B949E', 'red': '#FF4440', 'grid': '#1B2028',
        'levels': ('#2A0E0E', '#661111', '#A81919', '#E32626', '#FF3B30'),
        'langs': ('#FF3B30', '#BA2727', '#F0F6FC', '#8B949E', '#FF8B81', '#595E66')}
LIGHT = {'bg': '#FFFFFF', 'card': '#F6F8FA', 'line': '#D0D7DE', 'ink': '#1F2328',
         'muted': '#57606A', 'red': '#B91C1C', 'grid': '#ECEFF3',
         'levels': ('#F5E5E5', '#FFC5C2', '#FF8780', '#EF4840', '#CC1F1F'),
         'langs': ('#CC1F1F', '#FF6257', '#323942', '#68737D', '#F2A5A0', '#B4BBC4')}
CSS = '''<style>
text { font-family: "JetBrains Mono", "Fira Code", ui-monospace, "DejaVu Sans Mono", monospace; }
.snap { animation: snap .48s cubic-bezier(.16,1,.3,1) var(--d,0ms) both; }
.pulse { animation: pulse 3.2s ease-in-out infinite; }
@keyframes snap { from { opacity: 0; } to { opacity: 1; } }
@keyframes pulse { 50% { opacity: .48; } }
@media (prefers-reduced-motion: reduce) { .snap, .pulse { animation: none; } }
</style>'''


def rect(x, y, width, height, fill, *, stroke=None, radius=2, delay=None):
    outline = f' stroke="{stroke}"' if stroke else ''
    motion = f' class="snap" style="--d:{delay}ms"' if delay is not None else ''
    return f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" rx="{radius}" fill="{fill}"{outline}{motion}/>'


def px(x, y, size, fill, **kwargs):
    return rect(x, y, size, size, fill, **kwargs)


def text(x, y, value, color, size=13, *, weight=400, anchor='start'):
    return (f'<text x="{x:g}" y="{y:g}" fill="{color}" font-size="{size:g}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')


def svg(title, description, body, p, height, width=WIDTH):
    return ('<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" '
            f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>\n'
            f'{CSS}\n{rect(0, 0, width, height, p["bg"], radius=0)}\n' + '\n'.join(body) + '\n</svg>\n')


def panel(p, height, x=10, width=880):
    return rect(x, 8, width, height - 16, p['card'], stroke=p['line'], radius=8)


def prompt(p, section, command='', x=30):
    return [px(x, 29, 11, p['red']), text(x + 21, 40, section, p['ink'], 16, weight=700),
            text(x + 34 + len(section) * 10, 40, command, p['muted'], 12)]


def rule(x, y, width, p):
    return rect(x, y, width, 1, p['line'], radius=0)


def trim(value, length):
    value = ' '.join(value.split())
    return value if len(value) <= length else value[:length-1].rstrip() + '…'


def portrait_levels(path, side=26):
    if path.is_file():
        from PIL import Image, ImageOps

        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert('RGBA')
            matte = Image.new('RGBA', image.size, (16, 16, 16, 255))
            gray = Image.alpha_composite(matte, image).convert('L')
            gray = ImageOps.fit(gray, (side, side), Image.Resampling.LANCZOS, centering=(.5, .42))
            gray = ImageOps.autocontrast(gray, cutoff=1)
            return [min(4, value * 5 // 256) for value in gray.tobytes()]

    # A geometric terminal avatar with a visor and square shoulders.
    pixels = []
    for y in range(side):
        for x in range(side):
            tone = 1 if (x + y) % 7 == 0 else 0
            if 5 <= x <= 20 and 4 <= y <= 17 and (6 <= x <= 19 or 5 <= y <= 16):
                tone = 2 if y > 12 else 3
                if 8 <= x <= 17 and 8 <= y <= 11:
                    tone = 0 if x not in (9, 10, 15, 16) else 4
                if x in (11, 12, 13, 14) and y == 15:
                    tone = 4
            if y >= 19 and 3 + max(0, 21-y) <= x <= 22 - max(0, 21-y):
                tone = 1 + (x // 3 + y // 2) % 3
            pixels.append(tone)
    return pixels


def render_header(config, p, pixels):
    height = 328
    body = [panel(p, height), *prompt(p, 'profile', '~/README.md'), rule(30, 55, 840, p)]
    for row in range(19):
        for col in range(41):
            body.append(px(298 + col * 14, 66 + row * 13, 3, p['grid']))
    body.append(rect(29, 64, 245, 245, p['bg'], stroke=p['line'], radius=5))
    rng = random.Random(17)
    for index, tone in enumerate(pixels):
        y, x = divmod(index, 26)
        body.append(px(35 + x * 9, 70 + y * 9, 8, p['levels'][tone], delay=rng.randrange(40, 950)))
    name = ' '.join(config['name'].upper().split())
    normalized = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode() or '?'
    lines = textwrap.wrap(normalized, 21, break_on_hyphens=False)
    step = min(11, 560 // (6 * max(map(len, lines))), 108 // (len(lines) * 8 - 1))
    start_y = 150 - ((len(lines) - 1) * 8 + 7) * step / 2
    for line_index, line in enumerate(lines):
        for index, char in enumerate(line):
            if char == ' ':
                continue
            for y, row in enumerate(GLYPHS.get(char, GLYPHS['?'])):
                for x in range(5):
                    if row & (1 << (4 - x)):
                        body.append(px(300 + (index * 6 + x) * step, start_y + (line_index * 8 + y) * step,
                                       step - 1, p['levels'][3 + (y + x) % 2], delay=150 + y * 80 + rng.randrange(140)))
    body.extend([text(301, 92, f'@{config["username"]}  /  PROFILE', p['red'], 13, weight=700),
                 text(301, 229, trim(f'{config["subtitle"]} · {config["location"]}', 58), p['ink'], 16, weight=700),
                 rule(301, 262, 550, p)])
    for i, color in enumerate(p['levels']):
        body.append(px(301 + i * 17, 283, 13, color, delay=800 + i * 45))
    body.append(text(400, 294, 'CONTRIBUTION PIXEL TERMINAL', p['muted'], 12))
    return svg(config['name'], f'{config["subtitle"]} · {config["location"]} · @{config["username"]}', body, p, height)


def render_about(config, p):
    milestones = config['milestones']
    height = 79 + len(milestones) * 39
    body = [panel(p, height), *prompt(p, 'about', 'git log --graph'), rule(30, 54, 840, p),
            rect(38, 77, 2, (len(milestones)-1) * 39, p['levels'][3]),
            f'<path d="M39 77 L53 116 V155 L39 194" fill="none" stroke="{p["levels"][3]}" stroke-width="2"/>']
    for i, row in enumerate(milestones):
        y = 77 + i * 39
        node = 53 if i in (1, 2) else 39
        body.extend([rule(node+5, y-1, 65-node-5, p), px(node-5, y-5, 10, p['red'], delay=i*120),
                     text(68, y+5, row['hash'] + (' (HEAD -> main)' if i == 0 else ''), p['red'], 13, weight=700),
                     text(256, y+5, trim(row['message'], 65), p['ink'], 13),
                     text(865, y+5, row['date'], p['muted'], 12, anchor='end')])
    return svg('About — git log', ' · '.join(f'{row["date"]}: {row["message"]}' for row in milestones), body, p, height)


def icon(name, x, y, size, color):
    if name == 'email':
        markup = '<path d="M2 5h20v14H2zm0 1 10 8L22 6" fill="none" stroke="currentColor" stroke-width="2"/>'
    else:
        if not re.fullmatch(r'[a-z0-9]+', name):
            raise ValueError(f'Invalid icon slug: {name}')
        source = ElementTree.parse(ROOT / 'assets' / 'icons' / f'{name}.svg').getroot()
        path = source.find('{http://www.w3.org/2000/svg}path').attrib['d']
        markup = f'<path d="{escape(path, quote=True)}"/>'
    return (f'<svg x="{x:g}" y="{y:g}" width="{size}" height="{size}" viewBox="0 0 24 24" '
            f'fill="{color}" color="{color}">{markup}</svg>')


def render_stack(config, p):
    stack = config['stack']
    columns = math.ceil(len(stack) / 2)
    tile = 846 / columns
    height = 255
    body = [panel(p, height), *prompt(p, 'stack', 'ls ~/stack | wc -l'), rule(30, 54, 840, p),
            text(870, 40, f'{len(stack):02d} ITEMS', p['red'], 12, anchor='end')]
    for i, entry in enumerate(stack):
        row, col = divmod(i, columns)
        x, y = 30 + col * tile, 67 + row * 88
        body.extend([rect(x, y, tile-6, 79, p['bg'], stroke=p['line'], radius=5),
                     px(x+7, y+7, 5, p['levels'][3], delay=i*48),
                     icon(entry['icon'], x+(tile-38)/2, y+13, 32, p['red']),
                     text(x+(tile-6)/2, y+65, trim(entry['name'], max(8, int((tile-12)/7))), p['ink'], 11, anchor='middle')])
    return svg('Tech stack', ', '.join(entry['name'] for entry in stack), body, p, height)


def language_shares(languages):
    top = sorted(((name, count) for name, count in languages.items() if count > 0), key=lambda item: (-item[1], item[0]))
    if len(top) > 6:
        top = top[:5] + [('Other', sum(count for _, count in top[5:]))]
    total = sum(count for _, count in top)
    if not total:
        return []
    cells = [count * 100 // total for _, count in top]
    order = sorted(range(len(top)), key=lambda index: -(top[index][1] * 100 % total))
    for index in order[:100-sum(cells)]:
        cells[index] += 1
    return [(name, 100*count/total, cells[i]) for i, (name, count) in enumerate(top)]


def render_stats(data, p):
    height = 292
    body = [panel(p, height, width=433), panel(p, height, x=453, width=437),
            *prompt(p, 'stats'), *prompt(p, 'languages', x=473),
            rule(30, 54, 393, p), rule(473, 54, 397, p)]
    body.append(text(30, 76, 'ACTIVITY: 365 DAYS  /  STARS + REPOS: PUBLIC', p['muted'], 11))
    labels = ['Commits', 'PRs', 'Issues', 'Stars', 'Repos']
    maximum = max(data['stats']) or 1
    for i, (label, count) in enumerate(zip(labels, data['stats'])):
        x = 70 + i * 78
        filled = math.ceil(count * 10 / maximum)
        for row in range(10):
            y = 220 - row * 13
            for col in range(3):
                body.append(px(x-18+col*13, y, 11, p['grid']))
                if row < filled:
                    body.append(px(x-18+col*13, y, 11, p['levels'][min(4, 2+row//3)], delay=row*77+i*42))
        body.extend([text(x, 222-max(1, filled)*13, f'{count:,}', p['ink'], 13, weight=700, anchor='middle'),
                     text(x, 255, label, p['muted'], 11, anchor='middle')])

    shares = language_shares(data['languages'])
    colors = [p['langs'][i] for i, (_, _, count) in enumerate(shares) for _ in range(count)]
    for i in range(100):
        row, col = divmod(i, 10)
        fill = colors[i] if colors else p['grid']
        body.append(px(474+col*15, 83+row*15, 13, fill, delay=i*8 if colors else None))
    for i, (name, percent, _) in enumerate(shares):
        y = 92 + i*25
        body.extend([px(641, y-10, 11, p['langs'][i]), text(659, y, trim(name, 19), p['ink'], 12),
                     text(870, y, f'{percent:.1f}%', p['muted'], 12, anchor='end')])
    if not shares:
        body.append(text(641, 94, 'No public language data', p['muted'], 12))
    body.append(text(474, 255, 'CODE BYTES  /  PUBLIC NON-FORK REPOS', p['muted'], 11))
    summary = ', '.join(f'{label}: {count:,}' for label, count in zip(labels, data['stats']))
    summary += '. Languages: ' + (', '.join(f'{name} {percent:.1f}%' for name, percent, _ in shares) or 'none')
    return svg('GitHub stats and languages', summary, body, p, height)


def streaks(days, today):
    runs = []
    start = end = None
    for day in sorted(date.fromisoformat(key) for key, count in days.items() if count > 0):
        if end and day != end + timedelta(days=1):
            runs.append((start, end))
            start = None
        start = start or day
        end = day
    if start:
        runs.append((start, end))
    if not runs:
        return None, None
    current = runs[-1] if runs[-1][1] >= today - timedelta(days=1) else None
    longest = max(runs, key=lambda run: run[1] - run[0])
    return current, longest


def render_streak(data, p):
    height = 312
    first, today = contribution_window(data['today'])
    start = first - timedelta(days=(first.weekday()+1) % 7)
    current, longest = streaks(data['days'], today)
    body = [panel(p, height), *prompt(p, 'streak', 'git activity --last=365d'), rule(30, 54, 840, p),
            text(30, 78, f'{first:%Y-%m-%d}  →  {today:%Y-%m-%d}', p['muted'], 12),
            rect(680, 67, 1, 217, p['line'])]
    maximum = max(data['days'].values(), default=0) or 1
    month_column = -4
    for offset in range((today-start).days+1):
        day = start + timedelta(days=offset)
        col, row = divmod(offset, 7)
        if day < first:
            continue
        x, y = 31 + col*12, 118 + row*16
        if (day == first or day.day == 1) and col - month_column >= 3:
            body.append(text(x, 105, f'{day:%b}', p['muted'], 10))
            month_column = col
        count = data['days'].get(day.isoformat(), 0)
        level = math.ceil(count * 4 / maximum)
        cell = px(x, y, 10, p['levels'][level])
        if count and 23 <= col <= 28 and 1 <= row <= 5:
            cell = f'<g class="pulse" style="animation-delay:{(row+col)%5 * 120}ms">{cell}</g>'
        body.append(cell)
    body.append(text(31, 264, 'LESS', p['muted'], 10))
    for i, color in enumerate(p['levels']):
        body.append(px(67 + i*14, 254, 10, color))
    body.append(text(144, 264, 'MORE', p['muted'], 10))
    lines = [('Total Contributions', f'{data["total"]:,}', (first, today))]
    for label, run in [('Current Streak', current), ('Longest Streak', longest)]:
        amount = (run[1]-run[0]).days+1 if run else 0
        lines.append((label, f'{amount:,} day' + ('s' if amount != 1 else ''), run))
    summary = []
    for i, (label, amount, run) in enumerate(lines):
        y = 83 + i*75
        interval = f'{run[0]:%Y-%m-%d} → {run[1]:%Y-%m-%d}' if run else 'No streak in this window'
        body.extend([text(700, y, label, p['muted'], 12), text(700, y+28, amount, p['red'], 23, weight=700),
                     text(700, y+47, interval, p['ink'], 10)])
        summary.append(f'{label}: {amount} ({interval})')
    return svg('Contribution streak and heatmap', '; '.join(summary), body, p, height)


def render_projects(data, p):
    height = 380
    body = [panel(p, height), *prompt(p, 'projects', 'gh repo list --pinned'), rule(30, 54, 840, p)]
    summary = []
    for i in range(4):
        x, y = 30 + (i % 2)*425, 67 + (i // 2)*149
        body.append(rect(x, y, 415, 139, p['bg'], stroke=p['line'], radius=6))
        if i >= len(data['projects']):
            body.append(text(x+18, y+36, 'No public pinned repository in this slot', p['muted'], 12))
            continue
        repo = data['projects'][i]
        for dx, dy in [(0, 0), (1, 0), (0, 1), (0, 2), (1, 2)]:
            body.append(px(x+17+dx*6, y+17+dy*6, 5, p['red'], delay=i*100+dy*62))
        body.extend([text(x+38, y+34, trim(repo['name'], 28), p['red'], 16, weight=700),
                     rect(x+345, y+15, 54, 24, p['card'], stroke=p['line'], radius=5),
                     text(x+372, y+31, 'Public', p['muted'], 10, anchor='middle')])
        description = ' '.join((repo['description'] or 'No description provided.').split())
        for n, line in enumerate(textwrap.wrap(description, width=48, max_lines=2, placeholder='…')):
            body.append(text(x+18, y+62+n*18, line, p['ink'], 12))
        tag_x = x+18
        for tag in repo['tags']:
            label = trim(tag, 14)
            tag_width = 16 + len(label)*7
            body.extend([rect(tag_x, y+102, tag_width, 22, p['card'], stroke=p['line'], radius=4),
                         text(tag_x+8, y+117, label, p['muted'], 11)])
            tag_x += tag_width+7
        summary.append(f'{repo["name"]}: {description}')
    return svg('Pinned projects', '; '.join(summary) or 'No public pinned repositories', body, p, height)


def render_footer(p):
    height = 72
    status = 'git push origin main — Writing objects: 100% (48/48), done.'
    body = [panel(p, height), px(29, 30, 11, p['red'], delay=150), text(49, 41, status, p['ink'], 14)]
    for i, color in enumerate(p['levels']):
        body.append(px(785 + i*17, 30, 11, color, delay=250+i*90))
    return svg('Terminal status', status, body, p, height)


def render_social(key, label, p):
    width = 46 + len(label)*9
    body = [rect(1, 1, width-2, 34, p['card'], stroke=p['muted'], radius=5),
            icon(key, 9, 10, 16, p['red']), text(31, 23, label, p['ink'], 12, weight=700)]
    return svg(label, f'Open {label}', body, p, 36, width)


def social_picture(key, label, url):
    return (f'<a href="{escape(url, quote=True)}"><picture>\n'
            f'  <source media="(prefers-color-scheme: dark)" srcset="dist/social-{key}-dark.svg">\n'
            f'  <source media="(prefers-color-scheme: light)" srcset="dist/social-{key}-light.svg">\n'
            f'  <img alt="{escape(label, quote=True)}" src="dist/social-{key}-dark.svg">\n'
            '</picture></a>')


def demo_profile():
    today = date(2026, 1, 15)
    rng = random.Random(37)
    days = {}
    for i in range(365):
        day = today - timedelta(days=i)
        if i < 9 or 145 <= i < 170 or rng.random() < .61:
            days[day.isoformat()] = rng.choice([1, 2, 2, 3, 5, 8, 12])
    projects = [
        ('your-app', 'A placeholder for your main application and its core features.', ['TypeScript', 'React']),
        ('your-toolkit', 'A placeholder for your favorite developer tool or library.', ['Python', 'CLI']),
        ('your-experiment', 'A placeholder for an experiment or interactive prototype.', ['JavaScript', 'Three.js']),
        ('your-notes', 'A placeholder for technical notes or an open-source learning project.', ['Markdown', 'Docs']),
    ]
    return {'today': today, 'days': days, 'total': sum(days.values()), 'stats': [642, 87, 42, 158, 24],
            'languages': {'TypeScript': 38, 'JavaScript': 24, 'Python': 17, 'CSS': 10, 'HTML': 7, 'Shell': 4},
            'projects': [{'name': name, 'description': desc, 'tags': tags, 'url': ''} for name, desc, tags in projects]}


SECTIONS = {'header': 'Profile banner', 'about': 'About and milestone log', 'stack': 'Technology stack',
            'stats': 'GitHub activity stats and languages', 'streak': 'Contribution calendar and streaks',
            'projects': 'Pinned repositories', 'footer': 'Terminal status'}
SOCIALS = {'instagram': 'Instagram', 'github': 'GitHub', 'linkedin': 'LinkedIn', 'email': 'Email'}


def picture(section, alt):
    return (f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="dist/{section}-dark.svg">\n'
            f'  <source media="(prefers-color-scheme: light)" srcset="dist/{section}-light.svg">\n'
            f'  <img alt="{escape(alt, quote=True)}" src="dist/{section}-dark.svg" width="900">\n</picture>')


def markdown_url(url):
    parsed = urlsplit(url)
    if any(c.isspace() or c in '<>\\' for c in url) or not (
            (parsed.scheme == 'https' and parsed.hostname) or (parsed.scheme == 'mailto' and parsed.path)):
        raise ValueError(f'Provide an https:// or mailto: link: {url!r}')
    return f'<{url}>'


def render_readme(config, data, demo):
    parts = ['<!-- Generated by scripts/generate.py. Customize config.json instead. -->']
    parts.extend(picture(section, f'{config["name"]} — {SECTIONS[section]}') for section in ('header', 'about', 'stack'))
    if demo:
        parts.append('> **Demo data:** The stats, heatmap, and projects below are placeholders. [Set up live updates](SETUP.md).')
    else:
        parts.append('> Change the display name, bio milestones, stack, and social links in [`config.json`](config.json). GitHub activity and public pinned projects update automatically. See [`SETUP.md`](SETUP.md) for photo and workflow setup.')
    parts.extend(picture(section, SECTIONS[section]) for section in ('stats', 'streak', 'projects'))
    projects = [f'[{repo["name"]}]({markdown_url(repo["url"])})' for repo in data['projects'] if repo['url']]
    if projects:
        parts.append('**Open pinned projects:** ' + ' · '.join(projects))
    badges = []
    for key, label in SOCIALS.items():
        url = config['socials'].get(key, '')
        if key == 'github' and not url:
            url = f'https://github.com/{config["username"]}'
        if key == 'email' and url in ('mailto:you@example.com', 'mailto:'):
            url = ''
        if url:
            badges.append(social_picture(key, label, url))
    if badges:
        parts.append(' '.join(badges))
    parts.append(picture('footer', SECTIONS['footer']))
    return '\n\n'.join(parts) + '\n'


def load_config(path, username):
    config = json.loads(path.read_text(encoding='utf-8'))
    if username:
        config['username'] = username
    if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?', config['username']):
        raise ValueError('username must be a GitHub login')
    if not 1 <= len(' '.join(config['name'].split())) <= 64:
        raise ValueError('name must contain 1–64 characters')
    if not 5 <= len(config['milestones']) <= 6:
        raise ValueError('Provide 5–6 milestones')
    for row in config['milestones']:
        if not re.fullmatch(r'[a-fA-F0-9]{7}', row['hash']):
            raise ValueError('Each milestone hash must have 7 hex digits')
        date.fromisoformat(row['date'] + '-01')
    if not 1 <= len(config['stack']) <= 16:
        raise ValueError('Provide 1–16 stack items')
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=ROOT / 'config.json')
    parser.add_argument('--username', help='override the account in config.json')
    parser.add_argument('--avatar', type=Path, default=ROOT / 'assets' / 'farhan.webp')
    parser.add_argument('--demo', action='store_true', help='use deterministic sample data, no API access')
    args = parser.parse_args()
    try:
        config = load_config(args.config, args.username)
        token = os.environ.get('GITHUB_TOKEN')
        if not args.demo and (not token or config['username'] == 'your-username'):
            parser.error('For live mode set a real username and GITHUB_TOKEN; use --demo for an offline preview.')
        data = demo_profile() if args.demo else fetch_profile(config['username'], token)
        pixels = portrait_levels(args.avatar)
        outputs = {'README.md': render_readme(config, data, args.demo)}
        for theme, palette in [('dark', DARK), ('light', LIGHT)]:
            sections = {'header': render_header(config, palette, pixels), 'about': render_about(config, palette),
                        'stack': render_stack(config, palette), 'stats': render_stats(data, palette),
                        'streak': render_streak(data, palette), 'projects': render_projects(data, palette),
                        'footer': render_footer(palette)}
            outputs.update({f'dist/{section}-{theme}.svg': markup for section, markup in sections.items()})
            for key, label in SOCIALS.items():
                outputs[f'dist/social-{key}-{theme}.svg'] = render_social(key, label, palette)
        (ROOT / 'dist').mkdir(exist_ok=True)
        for target, content in outputs.items():
            if target.endswith('.svg'):
                ElementTree.fromstring(content)
        for target, content in outputs.items():
            (ROOT / target).write_text(content, encoding='utf-8')
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError, ElementTree.ParseError) as error:
        parser.exit(1, f'Generation failed: {error}\n')
    print(f'Generated README.md and {len(outputs)-1} SVGs ({"demo" if args.demo else "live"}).')


if __name__ == '__main__':
    main()
