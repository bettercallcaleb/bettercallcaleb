import json, os, re, urllib.request, urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from highlights import update as update_highlights

def count(query):
    url = 'https://api.github.com/search/issues?' + urllib.parse.urlencode({'q':'is:public author:bettercallcaleb '+query,'per_page':1})
    req = urllib.request.Request(url, headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'User-Agent':'caleb-profile'})
    with urllib.request.urlopen(req, timeout=20) as response:
        data = json.load(response)
    if data['incomplete_results'] or type(data['total_count']) != int or data['total_count'] < 0:
        raise ValueError('Invalid search result')
    return data['total_count']

def render(rows, title):
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="920" height="194" viewBox="0 0 920 194"><rect width="920" height="194" rx="16" fill="#0b1026"/><g font-family="DejaVu Sans,sans-serif" text-anchor="middle" font-weight="bold">'
    svg += f'<text x="460" y="28" fill="#c6cbea" font-size="15" letter-spacing="2">{title}</text>'
    for i, ((name, value), color) in enumerate(zip(rows,['#ffc26d','#58efd0','#b797ff','#ff8795'])):
        svg += f'<g transform="translate({115+i*230} 83)" fill="{color}"><circle r="40" opacity=".09"/><circle r="36" fill="none" stroke="{color}" stroke-dasharray="2 5"/><path d="M-18 -18H18Q17 6 3 10V18H12V22H-12V18H-3V10Q-17 6 -18 -18"/><path d="M-16 -13H-25Q-24 3 -10 3M16 -13H25Q24 3 10 3" fill="none" stroke="{color}" stroke-width="3"/><path fill="#151833" d="M0 -14L2 -9L8 -9L4 -5L5 1L0 -2L-5 1L-4 -5L-8 -9L-2 -9Z"/><text y="69" font-size="30">{value:,}</text><text y="96" font-size="17" fill="#e6ebff">{name}</text></g>'
    return svg+'</g></svg>'

def update():
    rows = [(name,count(q)) for name,q in [('Merged PRs','is:pr is:merged'),('Open PRs','is:pr is:open'),('Issues filed','is:issue'),('Issues closed','is:issue is:closed')]]
    if not any(v for _,v in rows) or rows[3][1]>rows[2][1]:
        raise ValueError('Unexpected totals')
    upstream = [(name, count('-user:bettercallcaleb ' + query)) for name, query in [
        ('merged', 'is:pr is:merged'), ('open', 'is:pr is:open'),
        ('closed without merge', 'is:pr is:closed is:unmerged')]]
    if upstream[0][1] > rows[0][1] or upstream[1][1] > rows[1][1]:
        raise ValueError('Unexpected upstream totals')
    date = datetime.now(timezone.utc).strftime('%Y-%m-%d UTC')
    title = 'PUBLIC GITHUB ACTIVITY   /   ' + date
    path = Path('README.md')
    readme = path.read_text()
    start, end = '<!-- upstream-activity:start -->', '<!-- upstream-activity:end -->'
    if readme.count(start) != 1 or readme.count(end) != 1:
        raise ValueError('Missing or duplicate activity markers')
    counts = ' · '.join(f'{value:,} {name}' for name, value in upstream)
    block = f'{start}\n<p align="center"><strong>Upstream pull requests (excluding my own repos):</strong> {counts} <br><sub>Last refreshed: {date} · The graphic above includes my own public repositories.</sub></p>\n{end}'
    updated, n = re.subn(re.escape(start) + r'.*?' + re.escape(end), lambda _: block, readme, flags=re.S)
    if n != 1:
        raise ValueError('Invalid activity marker order')
    updated, cards, _ = update_highlights(updated)
    Path('assets/activity.svg').write_text(render(rows,title))
    for i, card in enumerate(cards):
        Path(f'assets/{i}.svg').write_text(card)
    path.write_text(updated)

if __name__ == '__main__':
    update()
