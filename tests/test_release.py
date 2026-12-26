import os, sys, tempfile, threading, time, unittest, json
from pathlib import Path
from unittest.mock import patch
from engine import Engine, copy_snapshot, outputs, phones
class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"project"
        self.root.mkdir()
        (self.root/"settings.gradle").touch()
        (self.root/"gradlew").touch()
        self.stop=threading.Event()
        self.engine=Engine(lambda _:None,self.stop)
    def test_snapshot_restore(self):
        (self.root/"file").write_text("source")
        (self.root/"build").mkdir()
        (self.root/"external").symlink_to("/etc")
        dest=self.root.parent/"backup"
        copy_snapshot(self.root,dest,self.stop,{"build"})
        self.assertEqual((dest/"file").read_text(),"source")
        self.assertFalse((dest/"build").exists())
        self.assertTrue((dest/"external").is_symlink())
        self.assertEqual(dest.stat().st_mode&0o777,0o700)
        copy_snapshot(dest,self.root.parent/"restored",self.stop)
        self.assertEqual((self.root.parent/"restored/file").read_text(),"source")
    def test_snapshot_cancel(self):
        self.stop.set()
        dest=self.root.parent/"backup"
        with self.assertRaises(RuntimeError): copy_snapshot(self.root,dest,self.stop)
        self.assertFalse(dest.exists())
        self.assertFalse(list(dest.parent.glob(".partial-*")))
    def test_snapshot_overwrite(self):
        dest=self.root.parent/"backup";dest.mkdir()
        with self.assertRaises(RuntimeError):copy_snapshot(self.root,dest,self.stop)
    def test_snapshot_nested(self):
        with self.assertRaises(RuntimeError):copy_snapshot(self.root,self.root/"backup",self.stop)
    def test_process(self):
        self.assertEqual(self.engine.run([sys.executable,"-c","print('hello')"]),"hello\n")
    def test_failed_process(self):
        with self.assertRaisesRegex(RuntimeError,"Command failed"):
            self.engine.run([sys.executable,"-c","raise SystemExit(3)"])
    def test_timeout(self):
        started=time.monotonic()
        with self.assertRaisesRegex(RuntimeError,"timed out"):
            self.engine.run([sys.executable,"-c","import time;time.sleep(10)"],timeout=.15)
        self.assertLess(time.monotonic()-started,3)
    def test_cancel(self):
        timer=threading.Timer(.1,self.stop.set);timer.start()
        try:
            with self.assertRaisesRegex(RuntimeError,"Cancelled"):
                self.engine.run([sys.executable,"-c","import time;time.sleep(10)"])
        finally:timer.cancel()
    def test_unknown_mode(self):
        with self.assertRaisesRegex(RuntimeError,"Unknown"):
            self.engine.execute("bad",self.root)
    def test_multiple_usb_rejected(self):
        with patch("engine.locate",return_value="adb"),patch.object(self.engine,"run",return_value="a device usb:1\nb device usb:2"):
            with self.assertRaisesRegex(RuntimeError,"exactly one"):
                self.engine.execute("check",self.root)
    def create_artifact(self):
        folder=self.root/"app/build/outputs/apk/debug"
        folder.mkdir(parents=True,exist_ok=True)
        apk=folder/"app.apk";apk.write_bytes(b"old")
        (folder/"output-metadata.json").write_text(json.dumps({"variantName":"debug","elements":[{"outputFile":"app.apk","filters":[]}]}))
        return apk
    def test_artifact_changed(self):
        apk=self.create_artifact()
        before=outputs(self.root,":app:assembleDebug")
        apk.write_bytes(b"new artifact")
        self.assertNotEqual(before,outputs(self.root,":app:assembleDebug"))
    def test_stale_apk_refused(self):
        self.create_artifact()
        with patch("engine.locate",return_value="adb"),patch.object(self.engine,"run",side_effect=["a device usb:1","device",""]):
            with self.assertRaisesRegex(RuntimeError,"newly generated"):
                self.engine.execute("build",self.root)
    def test_build_install_launch_mock(self):
        apk=self.create_artifact()
        def run(args,**kw):
            if "devices" in args:return "abc device usb:1"
            if "get-state" in args:return "device"
            if ":app:assembleDebug" in args:apk.write_bytes(b"new artifact");return ""
            if "badging" in args:return "package: name='org.demo'\nlaunchable-activity: name='org.demo.Main'\n"
            if "install" in args:return "Success\n"
            if "start" in args:return "Status: ok\n"
            raise AssertionError(args)
        with patch("engine.locate",side_effect=lambda name:name),patch.object(self.engine,"run",side_effect=run) as mocked:
            self.engine.execute("build",self.root)
            self.assertIn("org.demo/org.demo.Main",mocked.call_args.args[0])
    def test_artifact_path_escape(self):
        apk=self.create_artifact()
        meta=apk.parent/"output-metadata.json"
        meta.write_text(json.dumps({"variantName":"debug","elements":[{"outputFile":"../../../../../gradlew","filters":[]}]}))
        self.assertEqual(outputs(self.root,":app:assembleDebug"),{})
    def test_github_readonly(self):
        with patch("engine.locate",return_value="gh"),patch.object(self.engine,"run") as cmd:
            self.engine.execute("github_status",self.root)
            self.assertEqual(cmd.call_args.args[0][:3],["gh","repo","view"])
