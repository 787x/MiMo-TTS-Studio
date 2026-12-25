"""Tag validation, release notes and retry-safe publishing via authenticated gh."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

NUMBER = r'(?:0|[1-9][0-9]*)'
TAG = re.compile(rf'v{NUMBER}\.{NUMBER}\.{NUMBER}(?:-(?:beta|rc)\.[1-9][0-9]*)?')


def version(tag):
    if not TAG.fullmatch(tag):
        raise ValueError('Expected vX.Y.Z, vX.Y.Z-beta.N or vX.Y.Z-rc.N')
    return tag[1:]


def stamp(tag, manifest):
    data, count = re.subn(r'(?m)^version[ \t]*=.*$', 'version=' + version(tag),
                          manifest.read_text(encoding='utf-8'))
    if count != 1:
        raise ValueError('Expected exactly one manifest version')
    manifest.write_text(data, encoding='utf-8')


def entry(log, ver):
    sections = re.split(r'(?m)^##[ \t]+(.+)$', log)
    for heading, body in zip(sections[1::2], sections[2::2]):
        if re.fullmatch(r'\[?v?' + re.escape(ver) + r'\]?(?:\s+.*)?', heading.strip()):
            return body.strip()
    return ''


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True).strip()


def changes(tag, sha):
    path = Path('CHANGELOG.md')
    if path.exists():
        body = entry(path.read_text(encoding='utf-8'), version(tag))
        if body:
            return body
    args = ['--sort=-version:refname', '--merged', sha, 'v*']
    previous = next((t for t in gh_git('tag', *args).splitlines()
                     if TAG.fullmatch(t) and '-' not in t and t != tag
                     and gh_git('rev-list', '-1', t) != sha), None)
    history = f'{previous}..{sha}' if previous else sha
    summary = gh_git('log', '-50', '--format=- %s (%h)', history)
    if previous:
        url = os.environ['GITHUB_SERVER_URL'] + '/' + os.environ['GITHUB_REPOSITORY']
        summary += f'\n\n[完整变更]({url}/compare/{previous}...{tag})'
    return summary


def gh_git(*args):
    return subprocess.check_output(['git', *args], text=True).strip()


def publish(tag):
    ver = version(tag)
    sha = os.environ['GITHUB_SHA']
    if gh_git('rev-list', '-1', tag) != sha:
        raise ValueError('Unexpected local tag target')
    package = Path('release', f'mimotts-{ver}.fpk')
    sums = Path('release/SHA256SUMS')
    with package.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if sums.read_text() != f'{digest}  {package.name}\n':
        raise ValueError('Checksum mismatch')
    marker = f'<!-- mimotts-ci {sha} {digest} -->'
    pre = '-' in ver
    api = 'repos/{owner}/{repo}'
    releases = json.loads(gh('api', '--paginate', '--slurp', api + '/releases?per_page=100'))
    existing = [r for page in releases for r in page if r['tag_name'] == tag]
    if existing:
        if len(existing) != 1 or not (existing[0]['body'] or '').startswith(marker):
            raise ValueError('Conflicting release, refusing overwrite')
        release = existing[0]
    else:
        warning = ('**预发布版**：尚未验证 beta、rc 与正式版之间的原位升级顺序。'
                   '建议在测试设备安装，提前备份数据。\n\n' if pre else '')
        notes = (marker + '\n' + warning + '## 更新内容\n' + changes(tag, sha) +
                 '\n\n## 安装与验证\nfnOS Linux x86-64 · 管理员在应用中心选择手动安装，'
                 f'上传 `{package.name}`。可用 `SHA256SUMS` 校验下载文件。\n\n'
                 '构建、自动化测试、FPK 校验和安全门槛已通过。未包含真实 MiMo 合成或 NAS 安装验收。')
        if gh('api', api + '/commits/' + tag, '--jq', '.sha') != sha:
            raise ValueError('Remote tag moved')
        release = json.loads(gh('api', api + '/releases', '-f', 'tag_name=' + tag,
                                '-f', 'target_commitish=' + sha, '-F', 'draft=true',
                                '-f', 'name=MiMo-TTS-Studio ' + tag, '-f', 'body=' + notes))
    endpoint = f"{api}/releases/{release['id']}"
    expected = {p.name: 'sha256:' + hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (package, sums)}
    missing = expected.copy()
    for asset in release['assets']:
        if asset.get('digest') != expected.get(asset['name']) or asset['name'] not in expected:
            raise ValueError('Conflicting asset')
        del missing[asset['name']]
    if not release['draft']:
        if missing:
            raise ValueError('Incomplete published release')
        return
    if missing:
        gh('release', 'upload', tag, *['release/' + name for name in missing])
    uploaded = json.loads(gh('api', endpoint))
    actual = {a['name']: a.get('digest') for a in uploaded['assets']}
    if actual != expected or not uploaded['draft'] or not uploaded['body'].startswith(marker):
        raise ValueError('Upload verification failed')
    target = gh('api', api + '/commits/' + tag, '--jq', '.sha')
    if target != sha:
        raise ValueError('Remote tag moved')
    gh('api', '-X', 'PATCH', endpoint, '-F', 'draft=false', '-F',
       'prerelease=' + str(pre).lower(), '-f', 'make_latest=' + ('false' if pre else 'legacy'))


if __name__ == '__main__':
    if sys.argv[1] == 'stamp':
        stamp(sys.argv[2], Path('artifacts/fpk/manifest'))
    elif sys.argv[1] == 'publish':
        publish(sys.argv[2])
    else:
        print(version(sys.argv[1]))
