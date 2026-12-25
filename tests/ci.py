"""Offline checks for the release and security gates. No GitHub credentials."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.dont_write_bytecode = True
import release
import security


class Checks(unittest.TestCase):
    def test_tags(self):
        for tag in ['v0.8.1', 'v0.8.1-rc.1', 'v0.8.1-beta.10']:
            self.assertEqual(release.version(tag), tag[1:])
        for tag in ['dev', 'v1', 'v1.2.3-rc', 'v1.2.3-alpha.1', 'v01.2.3', 'v1.2.3\nx']:
            with self.assertRaises(ValueError):
                release.version(tag)

    def test_notes(self):
        log = '## [v1.2.3] - date\nstable\n## 1.2.3-beta.1\nbeta'
        self.assertEqual(release.entry(log, '1.2.3'), 'stable')
        self.assertEqual(release.entry(log, '1.2.3-beta.1'), 'beta')
        self.assertFalse(release.entry(log, '1.2.4'))

    def test_stamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp, 'manifest')
            manifest.write_text('version=0.8.0\nappname=mimotts\n')
            release.stamp('v0.9.0-rc.1', manifest)
            self.assertEqual(manifest.read_text(), 'version=0.9.0-rc.1\nappname=mimotts\n')
            manifest.write_text('version=1\nversion=2\n')
            with self.assertRaises(ValueError):
                release.stamp('v0.9.0', manifest)

    @patch.dict(os.environ, GITHUB_SERVER_URL='https://github.com', GITHUB_REPOSITORY='a/b')
    @patch.object(release, 'gh_git', side_effect=['v1.1.0-rc.1\nv1.0.0', 'prior', '- fix'])
    def test_fallback_uses_stable_baseline(self, git):
        with patch.object(Path, 'exists', return_value=False):
            notes = release.changes('v1.1.0', 'abc')
        self.assertIn('- fix', notes)
        self.assertIn('compare/v1.0.0...v1.1.0', notes)

    def test_security(self):
        for score in ['6.9', '7.0', '9.9']:
            rule = {'id': 'fixture', 'properties': {'security-severity': score}}
            run = {'tool': {'driver': {'rules': [rule]}}, 'results': [{'ruleId': 'fixture'}]}
            with patch('builtins.print'):
                self.assertEqual(security.check({'runs': [run]}), float(score) >= 7)
        with self.assertRaises(ValueError):
            security.check({'runs': []})

    @patch.dict(os.environ, GITHUB_SHA='abc')
    @patch.object(release, 'gh_git', return_value='abc')
    def test_publish(self, git):
        with tempfile.TemporaryDirectory() as tmp:
            previous = Path.cwd()
            try:
                os.chdir(tmp)
                for tag in ['v1.0.0-beta.1', 'v1.0.0']:
                    with self.subTest(tag=tag):
                        self.exercise_publish(tag)
            finally:
                os.chdir(previous)

    def exercise_publish(self, tag):
        Path('release').mkdir(exist_ok=True)
        pkg = Path('release', f'mimotts-{tag[1:]}.fpk')
        pkg.write_bytes(b'fixture')
        sha = hashlib.sha256(pkg.read_bytes()).hexdigest()
        Path('release/SHA256SUMS').write_text(f'{sha}  {pkg.name}\n')
        records = []

        def github(*args):
            if '--paginate' in args:
                return json.dumps([records])
            if '--jq' in args:
                return 'abc'
            if 'draft=true' in args:
                body = next(x[5:] for x in args if x.startswith('body='))
                records.append(dict(id=1, tag_name=tag, draft=True, assets=[], body=body))
            if args[0] == 'release':
                for path in map(Path, args[3:]):
                    digest = hashlib.sha256(path.read_bytes()).hexdigest()
                    records[0]['assets'].append(dict(name=path.name, digest='sha256:' + digest))
                    if len(records[0]['assets']) == 1:
                        raise ConnectionError()
            if 'PATCH' in args:
                self.assertIn('prerelease=true' if '-' in tag else 'prerelease=false', args)
                self.assertIn('make_latest=false' if '-' in tag else 'make_latest=legacy', args)
                self.assertEqual('尚未验证' in records[0]['body'], '-' in tag)
                records[0]['draft'] = False
            return json.dumps(records[0])

        with patch.object(release, 'gh', github):
            with self.assertRaises(ConnectionError):
                release.publish(tag)
            self.assertTrue(records[0]['draft'])
            release.publish(tag)
            release.publish(tag)
            self.assertFalse(records[0]['draft'])
            self.assertEqual(len(records[0]['assets']), 2)
            records[0]['assets'][0]['digest'] = 'different'
            with self.assertRaises(ValueError):
                release.publish(tag)


if __name__ == '__main__':
    unittest.main()
