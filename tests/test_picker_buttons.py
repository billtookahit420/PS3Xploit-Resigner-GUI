"""Headless proof for the LOCAL picker buttons (2026-12-09
field fix).

Duane's report on the abeaabb9 build: the network-share
picks worked, but the local "Add Files..." / "Add Folder..."
buttons did nothing when clicked on his Kubuntu. The local
pickers used Qt's STATIC native QFileDialog calls; inside
an AppImage on KDE the native dialog leans on host
platform-theme / portal services and can die silently, and
the remembered last_add_dir can be an empty or stale path
(the network picks pass a real mounted path, which is why
they worked). The fix: every local picker uses Qt's
built-in dialog (DontUseNativeDialog) opened at a start dir
that always exists (MainWindow._dialog_start).

This test drives the REAL buttons: it clicks them, waits
for the QFileDialog to appear, asserts it is the built-in
dialog, feeds it a file / folder, accepts, and asserts the
RAP queue populated. One click runs with last_add_dir set
to a stale (nonexistent) path -- the suspected bad state.

Run offscreen with the family build venv's python:

    QT_QPA_PLATFORM=offscreen \
    LD_LIBRARY_PATH=<project>/proof/appimage-build/\
PS3XploitResignerGUI.AppDir/usr/lib \
    ~/workspace/recomp-tools-gui/.venv/bin/python \
        -m unittest tests.test_picker_buttons
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_TMP = Path(tempfile.mkdtemp(prefix="resigner-picker-test-"))
_DATA = _TMP / "data"
os.environ["PS3RESIGN_GUI_DATA_DIR"] = str(_DATA)

sys.path.insert(
    0, str(Path(__file__).resolve().parent.parent
           / "src" / "PS3XploitResignerGUI" / "app"))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QFileDialog, QPushButton)

import main as gui_main  # noqa: E402

RAP = b"R" * 16


def _find_dialog():
    for w in QApplication.topLevelWidgets():
        if isinstance(w, QFileDialog) and w.isVisible():
            return w
    return None


class PickerButtonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() \
            or QApplication(sys.argv)
        cls.win = gui_main.MainWindow()
        cls.win.show()
        # fixtures: one loose rap, one folder holding one
        cls.loose = _TMP / "loose.rap"
        cls.loose.write_bytes(RAP)
        cls.folder = _TMP / "rapfolder"
        cls.folder.mkdir()
        (cls.folder / "infolder.rap").write_bytes(RAP)

    @classmethod
    def tearDownClass(cls):
        cls.win.close()

    def _button(self, text):
        for b in self.win.findChildren(QPushButton):
            if b.text() == text:
                return b
        self.fail("button %r not found" % text)

    def _click_and_feed(self, button, feed):
        """Click `button`; when its QFileDialog appears,
        record it, call feed(dialog), and accept. Returns
        the dialog seen."""
        seen = {}

        def handler(tries=[0]):
            dlg = _find_dialog()
            if dlg is None:
                tries[0] += 1
                if tries[0] > 50:
                    self.fail("no QFileDialog appeared")
                QTimer.singleShot(100, handler)
                return
            # capture now: accept() destroys the C++ object
            seen["non_native"] = bool(
                dlg.options()
                & QFileDialog.Option.DontUseNativeDialog)
            feed(dlg)
            dlg.accept()

        QTimer.singleShot(100, handler)
        button.click()
        self.app.processEvents()
        return seen.get("non_native")

    def test_dialog_start_fallbacks(self):
        home = str(Path.home())
        self.assertEqual(
            gui_main.MainWindow._dialog_start(""), home)
        self.assertEqual(
            gui_main.MainWindow._dialog_start(
                "/nonexistent/stale/share/path"), home)
        self.assertEqual(
            gui_main.MainWindow._dialog_start(
                str(self.folder)), str(self.folder))
        self.assertEqual(
            gui_main.MainWindow._dialog_start(
                str(self.loose)), str(_TMP))

    def test_add_files_button_with_stale_start_dir(self):
        # the suspected bad state: remembered dir is gone
        self.win.settings["last_add_dir"] = \
            "/nonexistent/stale/share/path"
        before = self.win.rap_table.rowCount()
        non_native = self._click_and_feed(
            self._button("Add Files..."),
            lambda d: d.selectFile(str(self.loose)))
        self.assertTrue(
            non_native,
            "local picker must be the built-in dialog")
        self.assertEqual(
            self.win.rap_table.rowCount(), before + 1)

    def test_add_folder_button(self):
        before = self.win.rap_table.rowCount()
        non_native = self._click_and_feed(
            self._button("Add Folder..."),
            lambda d: d.selectFile(str(self.folder)))
        self.assertTrue(non_native)
        self.assertEqual(
            self.win.rap_table.rowCount(), before + 1)


if __name__ == "__main__":
    unittest.main()
