"""Inspect the fnpack archive without extracting it. No third-party dependencies."""
import io,json,pathlib,sys,tarfile
path=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'artifacts/mimotts.fpk')
with tarfile.open(path,'r:gz') as outer:
    manifest=outer.extractfile('manifest').read().decode()
    fields=dict(line.split('=',1) for line in manifest.splitlines() if '=' in line)
    fields={k.strip():v.strip() for k,v in fields.items()}
    if len(sys.argv)>2:
        assert fields['version']==sys.argv[2], (fields['version'],sys.argv[2])
    assert fields['platform']=='x86' and fields['appname']=='mimotts'
    assert fields['ctl_stop']=='true' and 'service_port' not in fields
    assert fields['disable_authorization_path']=='false' and fields['micro_app']=='true'
    for name in ['main','install_init','install_callback','upgrade_init','upgrade_callback','uninstall_init','uninstall_callback']:
        member=outer.getmember('cmd/'+name);assert member.mode&0o111
        script=outer.extractfile(member).read();assert b'\r' not in script and b'/vol1' not in script
    assert json.load(outer.extractfile('config/privilege'))['defaults']['run-as']=='package'
    resources=json.load(outer.extractfile('config/resource'))
    assert set(resources['api-scope'])=={'trim.file.sharedAccess','trim.file.userAcl'} and 'data-share' not in resources
    json.load(outer.extractfile('wizard/uninstall'))
    with tarfile.open(fileobj=io.BytesIO(outer.extractfile('app.tgz').read()),mode='r:gz') as app:
        members={m.name.removeprefix('./'):m for m in app.getmembers()}
        def read(name):return app.extractfile(members[name]).read()
        config=json.loads(read('ui/config'))['.url']['mimotts.main']
        assert config['gatewayPrefix']=='/app/mimotts' and config['gatewaySocket']=='app.sock' and not config['allUsers']
        assert read('agent/MiMoStudio.Agent')[:4]==b'\x7fELF' and members['agent/MiMoStudio.Agent'].mode&0o111
        assert 'agent/libcoreclr.so' in members and 'agent/ModelContextProtocol.dll' in members and 'agent/Agent.Shared.dll' in members
        for package in ('ModelContextProtocol', 'ModelContextProtocol.Core'):
            for notice in ('ModelContextProtocol.LICENSE', 'ModelContextProtocol.NOTICES'):
                assert any(n.startswith('server/licenses/'+package+'-') and n.endswith('/'+notice)
                           and m.size > 0 for n,m in members.items()), (package, notice)
        assert any(n.startswith('server/licenses/Microsoft.Extensions.AI.Abstractions-')
                   and n.endswith('.LICENSE') and m.size > 0 for n,m in members.items())
        assert read('server/MiMoStudio')[:4]==b'\x7fELF'
        assert members['server/MiMoStudio'].mode&0o111
        assert 'server/libcoreclr.so' in members and 'server/wwwroot/index.html' in members
        assert 'server/NLayer.dll' in members
        assert any('NLayer' in n and n.endswith('NLayer.LICENSE') for n in members)
        assert any('microsoft.netcore.app.runtime.linux-x64' in n and 'LICENSE' in n for n in members)
        assert any('microsoft.aspnetcore.app.runtime.linux-x64' in n and 'LICENSE' in n for n in members)
        assert all('node_modules/' not in n and '/.dev/' not in n and 'SeleVox' not in n and not n.endswith(('mimo-key','llm-private','sample.json','.partial','.pdb')) for n in members)
        deps=read('server/MiMoStudio.deps.json')
        assert b'linux-x64' in deps and b'WindowsDesktop' not in deps
print('PASS FPK metadata, scripts, gateway, non-root privilege, ELF/runtime, UI, notices, independence and clean payload')
