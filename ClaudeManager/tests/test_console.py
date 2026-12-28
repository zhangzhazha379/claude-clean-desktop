"""Run against synthetic responses and temporary metadata only."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import console as c
import diagnostics as d
import volumes as v

class ManagerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.enterContext(patch.object(c,'DATA',root))
        self.enterContext(patch.object(c,'CONFIG',root/'settings.json'))
        self.enterContext(patch.object(c.provision,'DESKTOPS',root/'desktops'))
        self.enterContext(patch.object(c.subprocess,'Popen',side_effect=AssertionError("Unexpected process")))
        self.create=self.enterContext(patch.object(c.provision,'create',side_effect=c.provision.get_item))
        self.snap=self.enterContext(patch.object(c.runtime,'snapshot',return_value={
            'docker':True,'wireguard':True,'items':{'3001':{'state':'running','relay':False}}}))
        self.meta=dict(name='测试中文',note='本地资料',color='blue',expected='')

    def test_basics(self):
        view=c.command(dict(op='status'))
        self.assertEqual([i['id'] for i in view['entries']],['3003','3001','3002','3000','web'])
        self.assertEqual(view['entries'][0]['project'],'ccdstudio')
        self.assertEqual(view['entries'][0]['kind'],'studio')
        self.assertFalse(c.CONFIG.exists())
        self.assertNotIn('network.json',json.dumps(view))

    def test_notes_and_registry(self):
        c.command(dict(op='edit',id='3001',**self.meta))
        c.command(dict(op='create',port=3145,**self.meta))
        saved=c.load()
        self.assertEqual(saved['3001']['name'],'测试中文')
        self.assertEqual(saved['3145']['project'],'ccddesk3145')
        self.assertNotIn('launcher',c.CONFIG.read_text(encoding='utf-8'))
        self.assertTrue(c.CONFIG.with_suffix('.bak').is_file())
        with self.assertRaises(RuntimeError):c.command(dict(op='create',port=3145,**self.meta))
        self.create.assert_called_once()

    def test_no_persisted_code(self):
        c.command(dict(op='edit',id='3001',**self.meta))
        rec=json.loads(c.CONFIG.read_text(encoding='utf-8'))
        rec['entries']['3001']['launcher']='badScript'
        c.CONFIG.write_text(json.dumps(rec))
        self.assertNotEqual(c.load()['3001']['launcher'],'badScript')
        c.CONFIG.write_text('invalid')
        with self.assertRaises(RuntimeError): c.load()
        self.assertEqual(c.CONFIG.read_text(),'invalid')

    def test_archive_guards(self):
        with self.assertRaises(RuntimeError): c.command(dict(op='archive',id='3001'))
        self.snap.return_value['items']['3001']['state']='stopped'
        c.command(dict(op='archive',id='3001'))
        with self.assertRaises(RuntimeError): c.command(dict(op='launch',id='3001'))
        c.command(dict(op='unarchive',id='3001'))
        self.assertFalse(c.load()['3001']['archived'])
        with self.assertRaises(RuntimeError): c.command(dict(op='stop',id='web'))

    def test_invalid_ip(self):
        for ip in ('127.0.0.1','localhost','0.0.0.0','/a','fd00::1'):
            with self.assertRaises(RuntimeError):c.meta('中文','blue','',ip)

    def test_studio_panels_are_separate(self):
        with patch.object(c.subprocess,'Popen') as launch:
            c.command({'op':'studio3003'})
            args=launch.call_args.args[0]
            self.assertEqual(Path(args[-1]),c.BASE/'GoldCage-Studio/control/host.py')
            self.assertNotIn('--enable',args)
            self.assertIn('-I',args)
            c.command({'op':'studio'})
            self.assertEqual(Path(launch.call_args.args[0][-1]),c.BASE/'StudioLink/control/host.py')

    def test_record_health(self):
        with patch.object(d,'probe',side_effect=[('1.1.1.1','US',300),('1.1.1.1','',200)]):
            c.command(dict(op='check',id='3001'))
        rec=c.load()['3001']['check']
        self.assertEqual(rec['latency'],'250 ms')
        self.assertTrue(rec['ok'])
        c.command(dict(op='edit',id='3001',name='A',color='orange',note='',expected='8.8.8.8'))
        self.assertFalse(c.load()['3001']['check'])

    def test_incomplete_probe(self):
        for results in ((None,None),(('1.1.1.1','US',2),None),(('1.1.1.1','US',2),('8.8.8.8','',2))):
            with patch.object(d,'probe',side_effect=results):
                self.assertFalse(d.check(c.base_item('3001'))['ok'])
        self.assertEqual(d.parse(b'ip=1.1.1.1\nloc=US\n','Cloudflare'),('1.1.1.1','US'))
        with self.assertRaises(ValueError):d.parse(b'127.0.0.1','ipify')
        self.snap.return_value['items']['3001']['state']='stopped'
        with self.assertRaises(RuntimeError):d.check(c.base_item('3001'))

    def test_aborted_restore_not_registered(self):
        with patch.object(v,'validate'),patch.object(v,'restore',side_effect=RuntimeError('cancel')):
            with self.assertRaises(RuntimeError):
                c.command(dict(op='restore',port=3145,directory='invalid',**self.meta))
        self.assertNotIn('3145',c.load())

if __name__=='__main__':unittest.main()
