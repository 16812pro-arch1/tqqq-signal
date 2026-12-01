"""Decide whether a scheduled run still needs to deliver this morning's signal."""
import json
import os
import sys
from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


def api(path, **query):
    url = f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}/{path}"
    request = Request(url + '?' + urlencode(query), headers={
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'Accept': 'application/vnd.github+json',
    })
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def already_delivered(workflow_file, sent_step, target):
    # Look back far enough to see a manual rerun of a previous day's workflow.
    since = (datetime.fromisoformat(target.replace('Z', '+00:00')) - timedelta(days=30)).date().isoformat()
    for page in range(1, 1000):
        runs = api(f'actions/workflows/{workflow_file}/runs', branch='main',
                   created='>=' + since, per_page=100, page=page)['workflow_runs']
        for run in runs:
            if (str(run['id']) == os.environ['GITHUB_RUN_ID']
                    or run['event'] not in ('schedule', 'workflow_dispatch', 'push')
                    or run['updated_at'] < target):
                continue
            jobs = api(f"actions/runs/{run['id']}/jobs", filter='latest', per_page=100)['jobs']
            for job in jobs:
                for step in job.get('steps', []):
                    if (step['name'] == sent_step and step['conclusion'] == 'success'
                            and (step.get('completed_at') or '') >= target):
                        return True
        if len(runs) < 100:
            return False
    raise RuntimeError('Too many workflow runs to check delivery')


def main():
    now = datetime.now(ZoneInfo('Asia/Seoul'))
    target = datetime.combine(now.date(), time(8), tzinfo=now.tzinfo)
    stamp = target.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    delivered = already_delivered(sys.argv[1], sys.argv[2], stamp)
    print('Already delivered today.' if delivered else 'Morning delivery is due.')
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        print(f"send={'false' if delivered else 'true'}", file=output)
        print(f'target={int(target.timestamp())}', file=output)


if __name__ == '__main__':
    main()
