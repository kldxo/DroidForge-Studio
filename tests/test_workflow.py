import unittest, tempfile, threading
from pathlib import Path
from unittest.mock import patch
from engine import Engine
class Workflow(unittest.TestCase):
    def test_compile_without_adb(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"settings.gradle").touch()
            (root/"gradlew").touch()
            engine=Engine(lambda s:None,threading.Event())
            with patch.object(engine,"run") as run, patch("engine.locate") as locate:
                engine.execute("compile",root)
                locate.assert_not_called()
                self.assertEqual(run.call_count,1)
    def test_git_read_only(self):
        engine=Engine(lambda s:None,threading.Event())
        with patch.object(engine,"run") as run, patch("engine.locate",return_value="/usr/bin/git"):
            engine.execute("git_status",".")
            self.assertEqual(run.call_args.args[0][-3:],["status","--short","--branch"])
    def test_invalid_task(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"settings.gradle").touch()
            with self.assertRaises(RuntimeError):
                Engine(print,threading.Event()).execute("compile",root,task="bad;cmd")
