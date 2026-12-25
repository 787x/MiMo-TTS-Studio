"""Evaluate local CodeQL results independently of GitHub alert upload."""
import json
from pathlib import Path
import sys


def check(report):
    if not report['runs']:
        raise ValueError('Missing CodeQL runs')
    blocked = False
    for run in report['runs']:
        tool = run['tool']
        rules = {r['id']: r for component in [tool['driver'], *tool.get('extensions', [])]
                 for r in component.get('rules', [])}
        for result in run['results']:
            rule = rules[result['ruleId']]
            score = rule.get('properties', {}).get('security-severity')
            if score is not None and float(score) >= 7:
                print('::error::High or critical CodeQL result', rule['id'])
                blocked = True
            else:
                print('::warning::CodeQL result', rule['id'])
    return blocked


if __name__ == '__main__':
    files = list(Path(sys.argv[1]).rglob('*.sarif'))
    if not files:
        sys.exit('Missing SARIF')
    sys.exit(any(check(json.loads(path.read_text())) for path in files))
