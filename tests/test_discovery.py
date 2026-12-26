import tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from discovery import discover_projects,is_project,inspect_environment
class Discovery(unittest.TestCase):
    def test_nested_and_exclusions(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name in ('work/app','build/private','.hidden/project'):
                x=p/name;x.mkdir(parents=True);(x/'settings.gradle.kts').touch()
            self.assertEqual(discover_projects([p,p]),[(p/'work/app').resolve()])
            self.assertFalse(is_project(p))
    def test_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for i in range(3):
                x=p/str(i);x.mkdir();(x/'settings.gradle').touch()
            self.assertEqual(len(discover_projects([p],limit=1)),1)
    def test_device_inspection(self):
        e=Mock();e.run.return_value='abc device usb:1\nxyz unauthorized usb:2'
        with patch('discovery.locate',side_effect=lambda n:'/bin/'+n):
            tools,devices,error=inspect_environment(e)
        self.assertEqual(devices,['abc']);self.assertIsNone(error);self.assertTrue(tools['adb'])
    def test_missing_adb(self):
        e=Mock()
        with patch('discovery.locate',side_effect=RuntimeError('missing')):
            tools,devices,error=inspect_environment(e)
        self.assertEqual(devices,[]);e.run.assert_not_called()
