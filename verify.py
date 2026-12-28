"""Run from Windows after dependency installation. No running Docker engine required."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import shutil
from unittest.mock import patch
import setup_desktops as s

def validate():
    p=s.p
    with tempfile.TemporaryDirectory() as td:
        base=Path(td)
        lab=base/'GoldCage-Lab'
        lab.mkdir()
        shutil.copyfile(p.LAB/'resolv.conf',lab/'resolv.conf')
        with patch.object(p,'LAB',lab),patch.object(s.console,'BASE',base),patch.object(s,'ROOT',base):
            for key in s.PORTS:
                (base/s.console.SPECS[key][3]).mkdir(exist_ok=True)
            assert s.render()=={p.DIRECT}
            projects=set()
            for key in s.PORTS:
                item=s.console.base_item(key)
                conf=p._config(item)
                net,desk=(conf['services'][n] for n in ('net','desktop'))
                assert net['ports']==[f'127.0.0.1:{key}:3000']
                assert 'cap_add' not in net and 'volumes' not in net
                assert desk['network_mode']=='service:net'
                assert len(desk['volumes'])==5 and all(isinstance(v,str) for v in desk['volumes'])
                assert conf['name'] not in projects
                projects.add(conf['name'])
                if key in ('3000','3003'):
                    assert net['labels']['local.claude.studio']==key
                try:
                    p._check(item,([('volume',item['project']+'_home',item['project'],'home','')],[]))
                except RuntimeError:
                    pass
                else:
                    raise AssertionError('unowned volume accepted')
            s.gateways({key:7900+i for i,key in enumerate(s.PORTS)})
            for key in (*s.PORTS,'3100'):
                item=s.console.base_item(key)
                conf=p._config(item)
                path=base/(key+'.yaml')
                path.write_text(json.dumps(conf),encoding='utf8')
                p._docker('compose','-f',str(path),'config','--quiet')
                net=conf['services']['net']
                assert net['volumes'][0]['read_only']
                assert net['volumes'][0]['source']==p.gateway_file(key).as_posix()
                assert 'private' not in str(conf['services']['desktop'])
            p.gateway_file('3003').unlink()
            try:
                p._config(s.console.base_item('3003'))
            except RuntimeError:
                pass
            else:
                raise AssertionError('missing proxy did not block startup')

if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run tests without -O')
    for folder in ['ClaudeManager/tests','GoldCage-Studio','GoldCage-Studio/control']:
        subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',folder],cwd=s.ROOT,check=True)
    validate()
    print('Desktop and network template checks passed.')
