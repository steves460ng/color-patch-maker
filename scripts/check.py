"""Quiet project check: one line on success, short failures otherwise.

Usage:
    python scripts/check.py                 # everything (what CI runs)
    python scripts/check.py PATH [PATH...]  # only tests related to these paths
    python scripts/check.py --ci            # everything; also write the result to the job summary

Checks, in order: release files are not committed, then pytest (offscreen Qt).
There is no formatter, linter or type checker in this project yet.
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / 'tests'
PACKAGE = 'color_patch_maker'
# Release builds go to GitHub Releases, never into the repository.
FORBIDDEN_COMMITTED = ('*.zip', '*.exe')
MAX_FAILURES = 20


def committed_release_files():
    result = subprocess.run(['git', 'ls-files', '--', *FORBIDDEN_COMMITTED], cwd=ROOT,
                            capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line]


def module_name(path):
    """color_patch_maker/gui/output.py -> color_patch_maker.gui.output (package for __init__)."""
    parts = list(path.with_suffix('').parts)
    if parts[-1] == '__init__':
        parts.pop()
    return '.'.join(parts)


def related_tests(paths):
    """Test files for the given paths; None means 'run everything'."""
    selected = set()
    test_files = sorted(TESTS.glob('test_*.py'))
    for raw in paths:
        path = Path(raw).resolve()
        try:
            relative = path.relative_to(ROOT)
        except ValueError:
            return None
        if relative.parts[:1] == ('tests',):
            if relative.name.startswith('test_') and relative.suffix == '.py':
                selected.add(path)
            elif relative.name == 'conftest.py' or relative.parts[1:2] == ('fixtures',):
                return None  # Shared test setup: everything may depend on it.
            continue
        if relative.parts[:1] != (PACKAGE,):
            if relative.suffix == '.py' or relative.name in ('requirements-dev.txt', 'pyproject.toml'):
                return None  # Scripts, dependencies: run everything.
            continue  # Docs and other non-code files have no tests.
        if relative.suffix != '.py':
            return None  # Package data (icons) can matter anywhere.
        name = module_name(relative)
        names = [name]
        # Every GUI test builds the whole window, so a GUI module or an engine
        # module the GUI imports reaches all GUI tests.
        gui_sources = ' '.join(f.read_text(encoding='utf-8') for f in (ROOT / PACKAGE / 'gui').glob('*.py'))
        if name.startswith(PACKAGE + '.gui') or re.search(r'\b' + re.escape(name) + r'\b', gui_sources):
            names.append(PACKAGE + '.gui')
        pattern = re.compile('|'.join(r'\b' + re.escape(n) + r'\b' for n in names))
        matches = [f for f in test_files if pattern.search(f.read_text(encoding='utf-8'))]
        if not matches:
            return None  # Nothing names it directly: do not guess, run everything.
        selected.update(matches)
    return sorted(selected)


def run_pytest(targets):
    env = dict(os.environ)
    env.setdefault('QT_QPA_PLATFORM', 'offscreen')
    env.setdefault('PYTHONIOENCODING', 'utf-8')
    command = [sys.executable, '-m', 'pytest', '-q', '--tb=line', '-rf', '-p', 'no:cacheprovider',
               *[str(t) for t in targets]]
    return subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')


def summarize_failure(output):
    """file:line + one-line error per failure, then pytest's final count line."""
    lines = output.replace(str(ROOT) + os.sep, '').splitlines()
    located = [line.strip() for line in lines if re.match(r'^\s*\S+\.py:\d+: ', line)]
    failed = [line.strip() for line in lines if line.startswith(('FAILED ', 'ERROR '))]
    errors = located or failed or [line for line in lines if 'Error' in line][:MAX_FAILURES]
    shown = errors[:MAX_FAILURES]
    if len(errors) > MAX_FAILURES:
        shown.append(f'... {len(errors) - MAX_FAILURES} more')
    final = next((line.strip('= ').strip() for line in reversed(lines) if line.strip()), '')
    return shown, final


def report(ok, lines, ci):
    print('\n'.join(lines))
    summary = os.environ.get('GITHUB_STEP_SUMMARY') if ci else None
    if summary:
        with open(summary, 'a', encoding='utf-8') as handle:
            handle.write('### check: ' + ('passed' if ok else 'failed') + '\n\n```\n' + '\n'.join(lines) + '\n```\n')
    return 0 if ok else 1


def main(argv):
    ci = '--ci' in argv
    paths = [a for a in argv if a != '--ci']
    started = time.monotonic()
    committed = committed_release_files()
    if committed:
        return report(False, ['check: FAILED (release files are committed; they belong on GitHub Releases)',
                              *committed[:MAX_FAILURES]], ci)
    targets = related_tests(paths) if paths else []
    if targets is not None and paths and not targets:
        return report(True, ['check: OK (no related tests for the given paths)'], ci)
    result = run_pytest(targets or [])
    elapsed = time.monotonic() - started
    scope = 'all tests' if not targets else f'{len(targets)} test file(s)'
    if result.returncode == 0:
        counts = next((line.strip('= ').split(' in ')[0] for line in reversed(result.stdout.splitlines()) if ' passed' in line), 'passed')
        return report(True, [f'check: OK ({counts}, {scope}, {elapsed:.1f}s)'], ci)
    shown, final = summarize_failure(result.stdout + '\n' + result.stderr)
    return report(False, [f'check: FAILED ({final or "pytest exit " + str(result.returncode)}, {scope})', *shown], ci)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
