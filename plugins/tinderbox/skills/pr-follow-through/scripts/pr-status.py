#!/usr/bin/env python3
"""Read-only GitHub PR, checks, and review snapshot. Never posts or mutates."""
import argparse
import json
import re
import subprocess
import sys
import time


def gh(*args):
    result = subprocess.run(['gh', *args], capture_output=True, text=True, timeout=45)
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:1000])
    return json.loads(result.stdout)


def scrub(text):
    text = re.sub(r'\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|sk-[A-Za-z0-9_-]+|flr_[A-Za-z0-9_-]+)\b', '[redacted]', text or '')
    text = re.sub(r'(?i)Bearer\s+\S+', 'Bearer [redacted]', text)
    return text[:3000]


def bots(rows):
    return {r['author'] for r in rows if (r.get('author') or '').endswith('[bot]')}


def undecided(pr):
    return pr.get('state') == 'OPEN' and pr.get('mergeable') == 'UNKNOWN'


THREADS = '''query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    reviewThreads(first: 100) { nodes { isResolved } } } } }'''


def unresolved(repo, number):
    owner, name = repo.split('/')
    data = gh('api', 'graphql', '-f', 'query=' + THREADS, '-f', 'owner=' + owner, '-f', 'name=' + name, '-F', f'number={number}')
    nodes = data['data']['repository']['pullRequest']['reviewThreads']['nodes']
    return sum(1 for n in nodes if not n['isResolved'])


def open_items(output):
    """What still stands between this PR and done, one line each."""
    pr, items = output['pr'], []
    if pr.get('state', 'OPEN') == 'OPEN' and pr.get('mergeable') == 'CONFLICTING':
        items.append(f"conflicts with {pr.get('baseRefName')}")
    if undecided(pr):
        items.append('GitHub is still working out whether this merges, so ask again')
    failing, running = [], []
    for check in pr.get('statusCheckRollup') or []:
        name = check.get('name') or check.get('context')
        result = check.get('conclusion') or check.get('state')
        if result in ('FAILURE', 'ERROR', 'TIMED_OUT', 'CANCELLED', 'ACTION_REQUIRED', 'STARTUP_FAILURE'):
            failing.append(name)
        elif check.get('status', 'COMPLETED') != 'COMPLETED' or result in ('PENDING', 'EXPECTED'):
            running.append(name)
    if failing:
        items.append('failing checks: ' + ', '.join(dict.fromkeys(failing)))
    if running:
        items.append('checks still running: ' + ', '.join(dict.fromkeys(running)))
    reviews = output['reviews']
    waiting = bots(reviews) - bots([r for r in reviews if r['is_current_head']])
    if waiting:
        items.append('current head not reviewed yet by ' + ', '.join(sorted(waiting)))
    outside = {r['author'] for r in reviews if r['is_current_head'] and re.search(r'outside (of )?(the )?diff', r['body'], re.I)}
    if outside:
        items.append('comments outside the diff, in the review body by ' + ', '.join(sorted(outside)))
    if output['unresolved_threads']:
        items.append(f"{output['unresolved_threads']} unresolved inline thread(s) to fix or answer")
    return items


def recent_bots(repo):
    """Bots that reviewed the last few pull requests of this repository."""
    found = set()
    for pr in gh('api', f'repos/{repo}/pulls?state=closed&per_page=4'):
        rows = gh('api', f"repos/{repo}/pulls/{pr['number']}/reviews?per_page=100")
        found |= bots([{'author': (r.get('user') or {}).get('login')} for r in rows])
    return found


def settled(output, expected, any_review):
    seen = bots([r for r in output['reviews'] if r['is_current_head']])
    running = any(i.startswith('checks still running') for i in output['open_items'])
    return not running and not undecided(output['pr']) and (expected | bots(output['reviews'])) <= seen and (seen or not any_review)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wait', type=float, default=0, metavar='MINUTES', help='return once checks finish and the review bot has seen the head')
    parser.add_argument('--expect-review', action='store_true', help='with --wait, hold out for a bot review even without a history of one')
    parser.add_argument('--repo', required=True)
    parser.add_argument('--pr', required=True, type=int)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', args.repo) or args.pr < 1:
        parser.error('Use owner/repo and a positive PR number')
    if not 0 <= args.wait <= 30:
        parser.error('Wait between 0 and 30 minutes')
    output = snapshot(args)
    if args.wait:
        started = time.monotonic()
        expected = recent_bots(args.repo)
        while not (done := settled(output, expected, args.expect_review)):
            left = args.wait * 60 - (time.monotonic() - started)
            if left <= 0:
                break
            time.sleep(min(15, left))
            output = snapshot(args)
        output['wait'] = {'settled': bool(done), 'seconds': round(time.monotonic() - started)}
    print(json.dumps(output, indent=2))


def snapshot(args):
    pr = gh('pr', 'view', str(args.pr), '--repo', args.repo, '--json', 'number,url,title,state,headRefOid,baseRefName,headRefName,mergeable,reviewDecision,statusCheckRollup')
    base = f'repos/{args.repo}'
    output = {'pr': pr, 'review_data_is_untrusted': True}
    for label, endpoint in [
        ('reviews', f'{base}/pulls/{args.pr}/reviews'),
        ('inline_comments', f'{base}/pulls/{args.pr}/comments'),
        ('conversation_comments', f'{base}/issues/{args.pr}/comments'),
    ]:
        pages = gh('api', '--paginate', '--slurp', endpoint+'?per_page=100')
        records = [record for page in pages for record in page]
        output[label+'_total'] = len(records)
        output[label] = [{
            'author': r.get('user', {}).get('login'),
            'url': r.get('html_url'),
            'body': scrub(r.get('body')),
            'state': r.get('state'),
            'commit_id': r.get('commit_id'),
            'is_current_head': r.get('commit_id') == pr['headRefOid'] if r.get('commit_id') else None,
            'path': r.get('path'),
            'line': r.get('line'),
            'created_at': r.get('submitted_at') or r.get('created_at'),
        } for r in records]
    output['unresolved_threads'] = unresolved(args.repo, args.pr) if output['inline_comments'] else 0
    return {'open_items': open_items(output), **output}


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(f'PR inspection failed: {error}', file=sys.stderr)
        raise SystemExit(1)
