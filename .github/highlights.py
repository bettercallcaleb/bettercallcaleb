import html
import json
import os
import re
import textwrap
import urllib.parse
import urllib.request

OWNER = 'bettercallcaleb'
QUERY = f'is:public author:{OWNER} is:pr is:merged -user:{OWNER}'
START = '<!-- merged-highlights:start -->'
END = '<!-- merged-highlights:end -->'

def api(path, params=None):
    url = 'https://api.github.com/' + path
    if params:
        url += '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'User-Agent': 'caleb-profile',
        'Accept': 'application/vnd.github+json',
    })
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.load(response)

def search():
    rows = []
    for page in range(1, 11):
        data = api('search/issues', {'q': QUERY, 'per_page': 100, 'page': page})
        if data['incomplete_results'] or not isinstance(data['total_count'], int) or data['total_count'] > 1000:
            raise ValueError('Incomplete merged PR search')
        rows.extend(data['items'])
        if len(rows) >= data['total_count']:
            return rows
        if not data['items']:
            break
    raise ValueError('Merged PR pagination incomplete')

def normalize(title):
    # Explicit branch-only title markers; do not guess semantic duplicates.
    return re.sub(r'^\s*\[(?:\d+(?:\.\d+)*\.x|backport)\]\s*', '', title, flags=re.I).strip().casefold()

def select(rows, limit=6):
    groups = {}
    for row in rows:
        m = re.fullmatch(r'https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/pull/([1-9][0-9]*)', row['html_url'])
        if not m or m[1].lower() == OWNER or row.get('user', {}).get('login','').lower() != OWNER:
            continue
        if not row.get('pull_request', {}).get('merged_at') and not row.get('closed_at'):
            continue
        key = (m[1].lower(), m[2].lower(), normalize(row['title']))
        # Prefer original over a branch-labelled duplicate, then most recent merge.
        rank = (normalize(row['title']) == row['title'].strip().casefold(), row.get('closed_at') or '')
        if key not in groups or rank > groups[key][0]:
            groups[key] = (rank, row, m.groups())
    picked = sorted(groups.values(), key=lambda group:(group[1].get('closed_at') or '', group[1]['html_url']), reverse=True)
    return [(row, parts) for _, row, parts in picked[:limit]]

def verified(rows):
    out = []
    for row, (owner, repo, number) in select(rows):
        pr = api(f'repos/{owner}/{repo}/pulls/{number}')
        if not pr.get('merged') or not pr.get('merged_at') or pr.get('user', {}).get('login','').lower() != OWNER or pr['base']['repo']['private'] or pr['base']['repo']['owner']['login'].lower() == OWNER:
            raise ValueError('Merged PR verification failed')
        out.append({'repo': repo, 'number': number, 'title': pr['title'], 'url': f'https://github.com/{owner}/{repo}/pull/{number}', 'merged_at':pr['merged_at']})
    if len(out)<3:
        raise ValueError('Not enough verified merged PRs')
    return sorted(out,key=lambda row:(row['merged_at'],row['url']),reverse=True)

def esc(s):
    return html.escape(str(s),quote=True)

def compact(text, width, max_lines):
    lines = textwrap.wrap(text, width=width, max_lines=max_lines, placeholder='…', break_long_words=True, break_on_hyphens=False)
    return lines or ['']

def render(row):
    title = ' '.join(row['title'].split())
    repo = compact(row['repo'],18,1)[0]
    lines = compact(title,32,2)
    sub = ''.join(f'<text x="20" y="{97+i*19}" font-family="DejaVu Sans,sans-serif" font-size="14" fill="#ced5ed">{esc(line)}</text>' for i,line in enumerate(lines))
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="300" height="134" viewBox="0 0 300 134"><rect width="100%" height="100%" rx="16" fill="#0b1026"/><rect x="20" y="20" width="9" height="9" rx="2" fill="#58efd0"/><text x="39" y="30" font-family="monospace" font-size="13" font-weight="700" fill="#58efd0">MERGED {esc(row["merged_at"][:10])}</text><text x="218" y="30" font-family="monospace" font-size="13" font-weight="700" fill="#58efd0">#{esc(row["number"])}</text><text x="19" y="68" font-family="DejaVu Sans,sans-serif" font-size="24" font-weight="700" fill="white">{esc(repo)}</text>{sub}</svg>'

def block(rows):
    cards = ' '.join(f'<a href="{esc(r["url"])}"><img width="32%" src="./assets/{i}.svg" alt="{esc(r["repo"]+" #"+r["number"]+" — "+r["title"])}"/></a>' for i,r in enumerate(rows[:3]))
    table = '\n'.join(f'<tr><td><strong><a href="{esc(r["url"])}">{esc(r["repo"])} #{esc(r["number"])}</a></strong></td><td>{esc(r["title"])}</td><td>{esc(r["merged_at"][:10])}</td></tr>' for r in rows)
    return f'{START}\n<p align="center">{cards}</p>\n{END}', f'<tbody>\n{table}\n</tbody>'

def update(readme):
    rows = verified(search())
    cards, table = block(rows)
    for pattern,replacement in [
        (re.escape(START)+r'.*?'+re.escape(END),cards),
        (r'<!-- merged-table:start -->.*?<!-- merged-table:end -->','<!-- merged-table:start -->\n'+table+'\n<!-- merged-table:end -->'),
    ]:
        readme,n=re.subn(pattern,lambda _:replacement,readme,flags=re.S)
        if n!=1:
            raise ValueError('Missing or duplicate merged highlight markers')
    return readme, [render(row) for row in rows[:3]], rows
