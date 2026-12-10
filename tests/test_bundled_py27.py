"""Bundled-python2.7 + run-lag regression tests.

Duane's field run (2026-12-10, ~05:13 EST): 29,466 RIFs
signed fine, but the installer package could not be
built -- his Kubuntu has no python2.7 and modern
Kubuntu doesn't offer it. The app now carries its own
python2.7 interpreter plus the engine's pkgcrypt
extension ready-built, so the package step asks nothing
of the host. The same night also showed the run lag
(a full queue recount + full state save after EVERY
signed file) and the slow startup (29k rows repainted
one at a time on restore).

Run with the venv python, QT_QPA_PLATFORM=offscreen.
The engine tests need no Qt; the GUI tests run
offscreen like tests/test_scale_add.py.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["PS3RESIGN_GUI_DATA_DIR"] = tempfile.mkdtemp(
    prefix="py27-test-data-")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent
                       / "src" / "PS3XploitResignerGUI" / "app"))

import resigner_engine as engine  # noqa: E402

from PySide6.QtWidgets import QApplication  # noqa: E402

import main as gui_main  # noqa: E402

_app = QApplication.instance() or QApplication(sys.argv)


class BundledPy27Tests(unittest.TestCase):
    def test_bundled_beats_system(self):
        tmp = tempfile.mkdtemp()
        try:
            fake_bin = Path(tmp) / "python2.7"
            fake_bin.write_text("#!/bin/sh\nexec true\n")
            fake_bin.chmod(0o755)
            with mock.patch.object(
                    engine, "BUNDLED_PY27_BIN", fake_bin), \
                    mock.patch.object(
                        engine, "is_windows",
                        lambda: False), \
                    mock.patch.object(
                        shutil, "which",
                        return_value="/usr/bin/python2.7"):
                self.assertEqual(engine.python27_path(),
                                 str(fake_bin))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_system_fallback_when_no_bundle(self):
        with mock.patch.object(
                engine, "BUNDLED_PY27_BIN",
                Path("/nonexistent/python2.7")), \
                mock.patch.object(
                    engine, "is_windows", lambda: False), \
                mock.patch.object(
                    shutil, "which",
                    return_value="/usr/bin/python2.7"):
            self.assertEqual(engine.python27_path(),
                             "/usr/bin/python2.7")

    def test_none_when_neither_exists(self):
        with mock.patch.object(
                engine, "BUNDLED_PY27_BIN",
                Path("/nonexistent/python2.7")), \
                mock.patch.object(
                    engine, "is_windows", lambda: False), \
                mock.patch.object(shutil, "which",
                                  return_value=None):
            self.assertIsNone(engine.python27_path())

    def test_py27_env_scrubs_python_vars(self):
        # The AppRun sets PYTHONHOME at the app's Python 3
        # tree; under a python2.7 that means 'no site
        # module at all' (proven 2026-12-10).
        with mock.patch.dict(os.environ, {
                "PYTHONHOME": "/some/python3/tree",
                "PYTHONPATH": "/some/python3/site-packages",
                "KEEP_ME": "yes"}, clear=False):
            env = engine.py27_env()
        self.assertNotIn("PYTHONHOME", env)
        self.assertNotIn("PYTHONPATH", env)
        self.assertEqual(env.get("KEEP_ME"), "yes")


class CarriedPkgcryptTests(unittest.TestCase):
    def _setup_engine_tree(self):
        tmp = Path(tempfile.mkdtemp())
        ps3py = tmp / "source" / "tools" / "ps3py"
        ps3py.mkdir(parents=True)
        (ps3py / "pkg.py").write_text("# dummy pkg.py\n")
        (ps3py / "setup.py").write_text("# dummy setup.py\n")
        carried = Path(tempfile.mkdtemp()) / "pkgcrypt.so"
        carried.write_bytes(b"fake-pkgcrypt-bytes")
        digest = hashlib.sha256(
            b"fake-pkgcrypt-bytes").hexdigest()
        return tmp, ps3py, carried, digest

    def test_carried_pkgcrypt_installed_without_build(self):
        tmp, ps3py, carried, digest = self._setup_engine_tree()
        try:
            with mock.patch.object(engine, "ENGINE_DIR", tmp), \
                    mock.patch.object(engine, "CARRIED_PKGCRYPT",
                                      carried), \
                    mock.patch.object(engine, "PKGCRYPT_SHA256",
                                      digest), \
                    mock.patch.object(engine, "is_windows",
                                      lambda: False):
                ok, reason = engine.ensure_pkgcrypt(
                    log=lambda _m: None)
            self.assertTrue(ok, reason)
            installed = ps3py / "pkgcrypt.so"
            self.assertTrue(installed.is_file())
            self.assertEqual(installed.read_bytes(),
                             b"fake-pkgcrypt-bytes")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.rmtree(carried.parent, ignore_errors=True)

    def test_damaged_carried_falls_back_honestly(self):
        tmp, ps3py, carried, digest = self._setup_engine_tree()
        try:
            carried.write_bytes(b"tampered")
            with mock.patch.object(engine, "ENGINE_DIR", tmp), \
                    mock.patch.object(engine, "CARRIED_PKGCRYPT",
                                      carried), \
                    mock.patch.object(engine, "PKGCRYPT_SHA256",
                                      digest), \
                    mock.patch.object(engine, "is_windows",
                                      lambda: False), \
                    mock.patch.object(engine, "python27_path",
                                      lambda: None):
                ok, reason = engine.ensure_pkgcrypt(
                    log=lambda _m: None)
            self.assertFalse(ok)
            self.assertIn("python2.7", reason)
            self.assertFalse((ps3py / "pkgcrypt.so").is_file())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.rmtree(carried.parent, ignore_errors=True)


class FakeTime:
    """Controllable clock for the throttle test."""

    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def time(self):
        return self.now


class RunLagTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.win = gui_main.MainWindow()
        self.win.rap_entries.clear()
        self.win.rap_table.setRowCount(0)
        folder = Path(self._tmp.name) / "raps"
        folder.mkdir()
        paths = []
        for i in range(200):
            p = folder / ("UP0001-TEST%05d_00-%016d.rap"
                          % (i, i))
            p.write_bytes(b"R" * 16)
            paths.append(str(p))
        self.win.add_paths("rap", paths)
        for e in self.win.rap_entries:
            e["status"] = "done"

    def tearDown(self):
        self.win.close()
        self.win.deleteLater()
        self._tmp.cleanup()

    def test_entry_status_throttles_saves(self):
        # 500 per-file callbacks inside one 3s window must
        # not save 500 times -- the quadratic run lag.
        saves = []
        orig_save = self.win._save_state
        self.win._save_state = lambda: saves.append(1)
        fake = FakeTime()
        try:
            with mock.patch.object(gui_main.time, "monotonic",
                                   fake.monotonic):
                for i in range(500):
                    self.win._entry_status("rap", i % 200,
                                           "done")
                first_window = len(saves)
                fake.now += 3.1
                self.win._entry_status("rap", 0, "done")
        finally:
            self.win._save_state = orig_save
        self.assertEqual(first_window, 1,
                         "500 callbacks in one window saved "
                         "%d times -- the per-file save is "
                         "back" % first_window)
        self.assertEqual(len(saves), 2)

    def test_restore_is_fast_and_complete(self):
        # A 3000-entry saved queue must restore in seconds
        # with painting batched, not minutes row by row.
        saved = {"raps": [{"path": "/tmp/r%05d.rap" % i,
                            "status": "queued"}
                           for i in range(3000)],
                 "pkgs": []}
        engine.STATE_PATH.write_text(json.dumps(saved))
        t0 = time.time()
        win2 = gui_main.MainWindow()
        elapsed = time.time() - t0
        try:
            self.assertEqual(win2.rap_table.rowCount(), 3000)
            self.assertEqual(len(win2.rap_entries), 3000)
            self.assertLess(
                elapsed, 20.0,
                "restoring 3000 rows took %.1fs -- the "
                "row-by-row repaint may be back" % elapsed)
        finally:
            win2.close()
            win2.deleteLater()


if __name__ == "__main__":
    unittest.main(verbosity=2)
