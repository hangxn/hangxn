"""Read profile data without running GitHub's CLI or external widget services."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


PROFILE_QUERY = """
query Profile($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    pinnedItems(first: 6, types: [REPOSITORY]) {
      nodes {
        ... on Repository {
          name description url isPrivate primaryLanguage { name }
          repositoryTopics(first: 4) { nodes { topic { name } } }
        }
      }
    }
  }
}
"""


def request(token, path, body=None):
    req = Request('https://api.github.com' + path,
                  data=None if body is None else json.dumps(body).encode(),
                  headers={'Authorization': f'Bearer {token}',
                           'Accept': 'application/vnd.github+json',
                           'Content-Type': 'application/json',
                           'X-GitHub-Api-Version': '2022-11-28',
                           'User-Agent': 'profile-pixel-terminal'})
    try:
        with urlopen(req, timeout=30) as response:
            return json.load(response), 'rel="next"' in response.headers.get('Link', '')
    except HTTPError as error:
        message = json.load(error).get('message', error.reason) if 'json' in error.headers.get('Content-Type', '') else error.reason
        raise RuntimeError(f'GitHub API {error.code} ({path.partition("?")[0]}): {message}') from None


def project(repo):
    tags = [repo['primaryLanguage']['name']] if repo['primaryLanguage'] else []
    tags.extend(item['topic']['name'] for item in repo['repositoryTopics']['nodes'])
    return {'name': repo['name'], 'description': repo['description'], 'url': repo['url'],
            'tags': list(dict.fromkeys(tags))[:3]}


def contribution_window(today):
    return today - timedelta(days=364), today


def fetch_profile(username, token):
    now = datetime.now(timezone.utc)
    first, today = contribution_window(now.date())
    payload, _ = request(token, '/graphql', {'query': PROFILE_QUERY, 'variables': {
        'login': username,
        'from': datetime.combine(first, time.min, timezone.utc).isoformat(),
        'to': now.isoformat(timespec='seconds'),
    }})
    if payload.get('errors'):
        raise RuntimeError('GitHub GraphQL: ' + '; '.join(item['message'] for item in payload['errors']))
    user = payload['data']['user']
    if not user:
        raise RuntimeError(f'GitHub user {username!r} was not found')
    contributions = user['contributionsCollection']
    calendar = contributions['contributionCalendar']
    days = {day['date']: day['contributionCount'] for week in calendar['weeks'] for day in week['contributionDays']
            if first.isoformat() <= day['date'] <= today.isoformat()}

    repos = []
    page = 1
    while True:
        query = urlencode({'type': 'owner', 'sort': 'full_name', 'per_page': 100, 'page': page})
        batch, more = request(token, f'/users/{quote(username)}/repos?{query}')
        repos.extend(repo for repo in batch if not repo['private'])
        if not more:
            break
        page += 1

    def repo_languages(repo):
        path = '/repos/' + quote(repo['full_name'], safe='/') + '/languages'
        return request(token, path)[0]

    languages = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for breakdown in pool.map(repo_languages, (repo for repo in repos if not repo['fork'])):
            for name, count in breakdown.items():
                languages[name] = languages.get(name, 0) + count

    return {'today': today, 'days': days, 'total': sum(days.values()),
            'stats': [contributions['totalCommitContributions'], contributions['totalPullRequestContributions'],
                      contributions['totalIssueContributions'], sum(repo['stargazers_count'] for repo in repos), len(repos)],
            'languages': languages,
            'projects': [project(repo) for repo in user['pinnedItems']['nodes'] if repo and not repo['isPrivate']][:4]}
