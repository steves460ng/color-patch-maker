"""PreToolUse hook for Bash: block a few commands and say what to use instead.

Blocked (exit 2, reason on stderr):
- git push to the default branch (main): work on a branch and merge through a PR
- reading build/dependency output (.venv, build, dist, release, *.egg-info) with cat/head/tail/less/more
Everything else passes. Running pytest directly stays allowed (docs/DEVELOPMENT.md uses it).
"""
import json
import re
import shlex
import subprocess
import sys

DEFAULT_BRANCH = 'main'
BLOCKED_READ = re.compile(r'(^|/)(\.venv|\.venv-build|build|dist|release)(/|$)|\.egg-info(/|$)')
READERS = {'cat', 'head', 'tail', 'less', 'more'}


def segments(command):
    for part in re.split(r'&&|\|\||[;|\n]', command):
        try:
            words = shlex.split(part, posix=True)
        except ValueError:
            words = part.split()
        while words and re.match(r'^\w+=', words[0]):
            words = words[1:]  # VAR=value prefixes
        if words:
            yield words


def current_branch():
    try:
        return subprocess.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ''


def pushes_default_branch(words):
    if words[:2] != ['git', 'push']:
        return False
    args = words[2:]
    if any(a in ('--all', '--mirror') for a in args):
        return True
    positional = [a for a in args if not a.startswith('-')]
    refspecs = positional[1:]  # first positional is the remote
    if not refspecs:
        return current_branch() == DEFAULT_BRANCH
    for spec in refspecs:
        target = spec.lstrip('+').split(':')[-1]
        if target in (DEFAULT_BRANCH, 'refs/heads/' + DEFAULT_BRANCH) or (target == 'HEAD' and current_branch() == DEFAULT_BRANCH):
            return True
    return False


def reads_blocked_file(words):
    return words[0] in READERS and any(BLOCKED_READ.search(w.replace('\\', '/')) for w in words[1:] if not w.startswith('-'))


def main():
    try:
        command = json.load(sys.stdin).get('tool_input', {}).get('command', '')
    except (ValueError, AttributeError):
        return 0
    for words in segments(command):
        if pushes_default_branch(words):
            print(f'Blocked: do not push to {DEFAULT_BRANCH}. Push a work branch and merge through a PR.', file=sys.stderr)
            return 2
        if reads_blocked_file(words):
            print('Blocked: build/dependency output (.venv, build, dist, release, *.egg-info) is not for reading. '
                  'Use python scripts/check.py or the source files instead.', file=sys.stderr)
            return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
