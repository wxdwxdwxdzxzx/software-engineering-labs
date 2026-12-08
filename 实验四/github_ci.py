"""Inspect this authorized repository's CI and download its own run artifacts."""
from pathlib import Path
import io
import json
import os
import subprocess
import sys
import zipfile

import requests

REPO = 'wxdwxdwxdzxzx/software-engineering-labs'
WORKTREE = Path(r'E:\CodexHome\worktrees\lab4-20261208\repo')
SUPPORT = Path(__file__).resolve().parent
session = requests.Session()
session.headers.update({'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'})


def authenticate():
    # Reuse Git's saved credential without logging or writing the credential.
    result = subprocess.run(['git', '-C', str(WORKTREE), 'credential', 'fill'],
        input='protocol=https\nhost=github.com\n\n', capture_output=True, text=True,
        env={**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GCM_INTERACTIVE': 'never'}, timeout=20)
    if result.returncode:
        raise RuntimeError('Saved Git credential unavailable; GitHub authentication is required.')
    credential = dict(x.split('=', 1) for x in result.stdout.splitlines() if '=' in x)
    if not credential.get('password'):
        raise RuntimeError('Git did not return an authenticated credential.')
    session.headers['Authorization'] = 'Bearer ' + credential['password']


def get(path):
    response = session.get('https://api.github.com/repos/'+REPO+path, timeout=40)
    if response.status_code in (401, 403) and 'Authorization' not in session.headers:
        authenticate()
        response = session.get('https://api.github.com/repos/'+REPO+path, timeout=40)
    response.raise_for_status()
    return response


def main():
    head = subprocess.run(['git','-C',str(WORKTREE),'rev-parse','HEAD'],
        capture_output=True,text=True,check=True).stdout.strip()
    runs = [r for r in get('/actions/runs?branch=codex%2Flab4-review-20261208&per_page=5').json()['workflow_runs'] if r['head_sha']==head]
    if not runs:
        print('No run visible for the experiment branch yet.')
        return
    run = runs[0]
    jobs = get('/actions/runs/'+str(run['id'])+'/jobs').json()['jobs']
    brief = {k: run[k] for k in ['id', 'name', 'event', 'head_sha', 'head_branch', 'status', 'conclusion', 'html_url', 'created_at', 'updated_at']}
    brief['jobs'] = [{k: j[k] for k in ['id', 'name', 'status', 'conclusion', 'html_url', 'steps']} for j in jobs]
    (SUPPORT/'latest_ci.json').write_text(json.dumps(brief, indent=2), encoding='utf8')
    print(json.dumps({**brief, 'jobs': [{k:j[k] for k in ['id','name','status','conclusion']} for j in jobs]}, ensure_ascii=False))
    if '--download' not in sys.argv:
        return
    assert run['status'] == 'completed', 'CI still running.'
    artifacts = get('/actions/runs/'+str(run['id'])+'/artifacts').json()['artifacts']
    authenticate()
    for a in artifacts:
        data = get('/actions/artifacts/'+str(a['id'])+'/zip').content
        out = SUPPORT/'ci_artifacts'/str(run['id'])/a['name']
        out.mkdir(parents=True, exist_ok=True)
        (out.parent/(a['name']+'.zip')).write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist():
                dest = (out/info.filename).resolve()
                assert dest.is_relative_to(out.resolve()), info.filename
            z.extractall(out)
        print('Downloaded', a['name'], 'to', out)
    if run['conclusion'] == 'success':
        out = WORKTREE/'实验四/test/ci'
        out.mkdir(exist_ok=True)
        (out/'run.json').write_text(json.dumps(brief, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
