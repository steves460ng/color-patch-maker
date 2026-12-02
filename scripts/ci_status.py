"""Latest CI run for the current branch, briefly (GitHub REST via `gh api` only).

Usage: python scripts/ci_status.py [BRANCH]
- running or queued: one line; success: one line
- failure: for each failed job, only the check step's output (at most 40 lines)
- gh missing or not authorised: one line asking for the Job summary instead
"""
import json
import re
import subprocess
import sys

REPO = 'steves460ng/color-patch-maker'
MAX_LINES = 40
UNAVAILABLE = 'ci-status: CI results are not available here. Paste the Job summary from the Actions tab.'
TIMESTAMP = re.compile(r'^﻿?\d{4}-\d\d-\d\dT[\d:.]+Z ?')


def gh(path, raw=False):
    try:
        result = subprocess.run(['gh', 'api', path], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout if raw else json.loads(result.stdout)


def current_branch():
    result = subprocess.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], capture_output=True, text=True)
    return result.stdout.strip()


def check_step_output(log):
    """Lines of the step that runs scripts/check.py; the whole log tail if not found."""
    lines = [TIMESTAMP.sub('', line) for line in log.splitlines()]
    start = next((i for i, line in enumerate(lines) if line.startswith('##[group]Run ') and 'check.py' in line), None)
    if start is None:
        body = [line for line in lines if line and not line.startswith('##[')]
        return body[-MAX_LINES:]
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith('##[group]Run ')), len(lines))
    body = [line for line in lines[start + 1:end] if line and not line.startswith(('##[group]', '##[endgroup]'))]
    # Skip the echoed script lines and environment block before the real output.
    body = [line for line in body if not line.startswith(('  ', 'shell:', 'env:')) and '\x1b[36;1m' not in line]
    return body[:MAX_LINES]


def main(argv):
    branch = argv[0] if argv else current_branch()
    runs = gh(f'repos/{REPO}/actions/runs?branch={branch}&per_page=1')
    if runs is None:
        print(UNAVAILABLE)
        return 2
    if not runs.get('workflow_runs'):
        print(f'ci-status: no CI run for {branch} yet (a run can take a minute to appear after a push)')
        return 0
    run = runs['workflow_runs'][0]
    label = f"{run['name']} #{run['run_number']} {run['head_sha'][:7]} on {branch}"
    if run['status'] != 'completed':
        print(f"ci-status: {run['status']} - {label}")
        return 0
    if run['conclusion'] == 'success':
        print(f'ci-status: success - {label}')
        return 0
    print(f"ci-status: {run['conclusion']} - {label} - {run['html_url']}")
    jobs = gh(f"repos/{REPO}/actions/runs/{run['id']}/jobs?per_page=100") or {'jobs': []}
    for job in jobs['jobs']:
        if job.get('conclusion') not in ('failure', 'timed_out'):
            continue
        failed_steps = [step['name'] for step in job.get('steps', []) if step.get('conclusion') == 'failure']
        print(f"-- {job['name']}: failed step {', '.join(failed_steps) or '?'}")
        log = gh(f"repos/{REPO}/actions/jobs/{job['id']}/logs", raw=True)
        if log is None:
            print('   (log not available)')
            continue
        for line in check_step_output(log):
            print('   ' + line)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
