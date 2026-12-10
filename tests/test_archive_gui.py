"""Headless proof for archive input through the GUI's own
pick/queue logic (2026-12-09 feature).

Drives MainWindow.add_paths() and MainWindow._set_console_file()
-- the exact methods the file dialogs call -- with archives
placed under /tmp, standing in for a mounted network share
(a non-home path the app must only READ). Asserts:

* a .zip and a .7z of dummy .raps get their .raps queued,
  with the queue pointing into LOCAL scratch under the app
  data dir's cache -- never into the "share";
* one archive holding act.dat + idps.hex resolves BOTH
  console files through _set_console_file();
* an archive with no .rap inside, a corrupt archive, and an
  archive with no act.dat each produce a recorded plain
  error (window._last_input_errors) and change nothing --
  no traceback, no silent no-op;
* MainWindow.add_folder() (the Add Folder flow) queues the
  .raps from a folder holding ONLY archives, queues loose +
  archived .raps from a mixed folder, and leaves a plain
  "nothing found" note (window._last_folder_note, also in
  the log) for a folder with nothing usable;
* every source archive's sha256 is identical before/after.

Run offscreen with the family build venv's python. This VM
has no system libEGL, so borrow the bundled one from the
last AppDir build via LD_LIBRARY_PATH (source-level runs
only; the packaged smoke proves the shipped bundle):

    QT_QPA_PLATFORM=offscreen \
    LD_LIBRARY_PATH=<project>/proof/appimage-build/\
PS3XploitResignerGUI.AppDir/usr/lib \
    ~/workspace/recomp-tools-gui/.venv/bin/python \
        -m unittest tests.test_archive_gui
"""
import hashlib
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_TMP = Path(tempfile.mkdtemp(prefix="resigner-gui-test-"))
_DATA = _TMP / "data"
os.environ["PS3RESIGN_GUI_DATA_DIR"] = str(_DATA)

sys.path.insert(
    0, str(Path(__file__).resolve().parent.parent
           / "src" / "PS3XploitResignerGUI" / "app"))

try:
    import py7zr
except ImportError:
    py7zr = None

RAP = b"R" * 16
ACT = b"D" * 4152
IDPS = bytes(range(16))


def _sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class ArchiveGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication([])

        # The "share": a folder under /tmp (NOT the home
        # dir, NOT the app data dir) holding zipped files,
        # exactly Duane's field setup.
        cls.share = Path("/tmp") / (
            "resigner-fake-share-%d" % os.getpid())
        cls.share.mkdir(parents=True, exist_ok=True)
        cls.raps_zip = cls.share / "raps.zip"
        with zipfile.ZipFile(cls.raps_zip, "w") as zf:
            zf.writestr(
                "UP0001-DUMMY00001_00-0000000000000000.rap",
                RAP)
            zf.writestr(
                "more/EP0002-DUMMY00002_00-0000000000000000"
                ".rap", RAP)
        cls.raps_7z = cls.share / "raps.7z"
        if py7zr is not None:
            with py7zr.SevenZipFile(cls.raps_7z, "w") as sz:
                sz.writestr(
                    RAP,
                    "UP0003-DUMMY00003_00-0000000000000000"
                    ".rap")
        cls.console_7z = cls.share / "console.7z"
        if py7zr is not None:
            with py7zr.SevenZipFile(cls.console_7z, "w") as sz:
                sz.writestr(ACT, "myconsole/act.dat")
                sz.writestr(IDPS, "myconsole/idps.hex")
        cls.empty_zip = cls.share / "empty.zip"
        with zipfile.ZipFile(cls.empty_zip, "w") as zf:
            zf.writestr("notes.txt", b"nothing here")
        cls.corrupt_zip = cls.share / "corrupt.zip"
        cls.corrupt_zip.write_bytes(b"PK?? not really" * 64)

        # Folders for the Add Folder flow (Duane's field
        # case: he picked the FOLDER holding his zips and
        # nothing was added).
        cls.folder_archives = cls.share / "folder-of-archives"
        cls.folder_archives.mkdir()
        cls.packed_zip = cls.folder_archives / "packed.zip"
        with zipfile.ZipFile(cls.packed_zip, "w") as zf:
            zf.writestr(
                "UP0004-FOLD00004_00-0000000000000000.rap",
                RAP)
            zf.writestr(
                "deep/EP0005-FOLD00005_00-0000000000000000"
                ".rap", RAP)
        cls.packed_7z = cls.folder_archives / "packed.7z"
        if py7zr is not None:
            with py7zr.SevenZipFile(cls.packed_7z, "w") as sz:
                sz.writestr(
                    RAP,
                    "UP0006-FOLD00006_00-0000000000000000"
                    ".rap")
        cls.folder_mixed = cls.share / "folder-mixed"
        cls.folder_mixed.mkdir()
        cls.loose_rap = cls.folder_mixed / (
            "UP0007-FOLD00007_00-0000000000000000.rap")
        cls.loose_rap.write_bytes(RAP)
        cls.mixed_zip = cls.folder_mixed / "mixed.zip"
        with zipfile.ZipFile(cls.mixed_zip, "w") as zf:
            zf.writestr(
                "EP0008-FOLD00008_00-0000000000000000.rap",
                RAP)
        cls.folder_empty = cls.share / "folder-empty"
        cls.folder_empty.mkdir()
        (cls.folder_empty / "notes.txt").write_bytes(
            b"nothing usable here")

        cls.hashes = {p: _sha256(p) for p in
                      [cls.raps_zip, cls.empty_zip,
                       cls.corrupt_zip, cls.packed_zip,
                       cls.mixed_zip]
                      + ([cls.raps_7z, cls.console_7z,
                          cls.packed_7z]
                         if py7zr is not None else [])}

        import main as app_main
        import resigner_engine as engine
        cls.engine = engine
        cls.win = app_main.MainWindow()
        cls.win.show()
        # First-run setup runs in a worker; wait for the
        # carried engine to land so teardown is clean.
        deadline = time.time() + 120
        while time.time() < deadline:
            cls.app.processEvents()
            if engine.engine_ready() and not cls.win._workers:
                break
            time.sleep(0.05)
        cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        # Mirror main()'s orderly teardown.
        cls.win.close()
        cls.win.deleteLater()
        cls.app.processEvents()
        for p, h in cls.hashes.items():
            assert _sha256(p) == h, \
                "source archive was modified: %s" % p

    def test_raps_queued_from_zip_and_7z_on_share(self):
        picks = [str(self.raps_zip)]
        if py7zr is not None:
            picks.append(str(self.raps_7z))
        added = self.win.add_paths("rap", picks)
        expect = 3 if py7zr is not None else 2
        self.assertEqual(added, expect)
        self.assertEqual(self.win._last_input_errors, [])
        scratch = str(_DATA / "cache" / "archive-scratch")
        names = set()
        for e in self.win.rap_entries:
            self.assertTrue(
                e["path"].startswith(scratch),
                "queued rap is not in local scratch: %s"
                % e["path"])
            self.assertFalse(
                e["path"].startswith(str(self.share)))
            self.assertTrue(Path(e["path"]).is_file())
            names.add(Path(e["path"]).name)
        self.assertEqual(names, {
            "UP0001-DUMMY00001_00-0000000000000000.rap",
            "EP0002-DUMMY00002_00-0000000000000000.rap",
        } | ({"UP0003-DUMMY00003_00-0000000000000000.rap"}
             if py7zr is not None else set()))

    @unittest.skipIf(py7zr is None, "py7zr not available")
    def test_console_files_resolve_from_one_archive(self):
        ok = self.win._set_console_file(
            "act_dat", str(self.console_7z))
        self.assertTrue(ok)
        act_path = self.win.act_dat_edit.text()
        self.assertTrue(act_path.startswith(
            str(_DATA / "cache" / "archive-scratch")))
        self.assertEqual(Path(act_path).read_bytes(), ACT)
        ok = self.win._set_console_file(
            "idps_hex", str(self.console_7z))
        self.assertTrue(ok)
        idps_path = self.win.idps_hex_edit.text()
        self.assertEqual(Path(idps_path).read_bytes(), IDPS)

    def _drop_entries_from(self, n0):
        """Remove the queue entries a folder test added, so
        the other tests still see only their own entries
        (the window is shared across this class)."""
        while len(self.win.rap_entries) > n0:
            row = len(self.win.rap_entries) - 1
            self.win.rap_table.removeRow(row)
            del self.win.rap_entries[row]

    def test_folder_of_archives_populates_queue(self):
        n0 = len(self.win.rap_entries)
        try:
            added = self.win.add_folder(
                "rap", str(self.folder_archives))
            expect = 3 if py7zr is not None else 2
            self.assertEqual(added, expect)
            self.assertEqual(
                len(self.win.rap_entries), n0 + expect)
            self.assertIsNone(self.win._last_folder_note)
            self.assertEqual(self.win._last_input_errors, [])
            scratch = str(_DATA / "cache" / "archive-scratch")
            names = set()
            for e in self.win.rap_entries[n0:]:
                self.assertTrue(
                    e["path"].startswith(scratch),
                    "queued rap is not in local scratch: %s"
                    % e["path"])
                self.assertTrue(Path(e["path"]).is_file())
                names.add(Path(e["path"]).name)
            self.assertEqual(names, {
                "UP0004-FOLD00004_00-0000000000000000.rap",
                "EP0005-FOLD00005_00-0000000000000000.rap",
            } | ({"UP0006-FOLD00006_00-0000000000000000.rap"}
                 if py7zr is not None else set()))
        finally:
            self._drop_entries_from(n0)

    def test_folder_mixed_queues_loose_and_archived(self):
        n0 = len(self.win.rap_entries)
        try:
            added = self.win.add_folder(
                "rap", str(self.folder_mixed))
            self.assertEqual(added, 2)
            self.assertIsNone(self.win._last_folder_note)
            new = self.win.rap_entries[n0:]
            loose = [e for e in new if e["path"].startswith(
                str(self.folder_mixed))]
            archived = [e for e in new
                        if "archive-scratch" in e["path"]]
            self.assertEqual(len(loose), 1)
            self.assertEqual(
                Path(loose[0]["path"]), self.loose_rap)
            self.assertEqual(len(archived), 1)
            self.assertEqual(
                Path(archived[0]["path"]).name,
                "EP0008-FOLD00008_00-0000000000000000.rap")
        finally:
            self._drop_entries_from(n0)

    def test_empty_folder_says_so_and_changes_nothing(self):
        n0 = len(self.win.rap_entries)
        added = self.win.add_folder(
            "rap", str(self.folder_empty))
        self.assertEqual(added, 0)
        self.assertEqual(len(self.win.rap_entries), n0)
        note = self.win._last_folder_note
        self.assertIsNotNone(note)
        self.assertIn(
            "No .rap files or archives containing .rap "
            "files were found in that folder", note)
        self.assertIn(note, self.win.log_view.toPlainText())

    def test_bad_archives_are_plain_errors(self):
        n0 = len(self.win.rap_entries)
        self.win.add_paths("rap", [str(self.empty_zip)])
        self.assertEqual(len(self.win.rap_entries), n0)
        self.assertTrue(any(
            "no .rap files found inside" in e
            for e in self.win._last_input_errors),
            self.win._last_input_errors)
        self.win.add_paths("rap", [str(self.corrupt_zip)])
        self.assertEqual(len(self.win.rap_entries), n0)
        self.assertTrue(any(
            "could not extract" in e
            for e in self.win._last_input_errors),
            self.win._last_input_errors)
        before = self.win.act_dat_edit.text()
        ok = self.win._set_console_file(
            "act_dat", str(self.empty_zip))
        self.assertFalse(ok)
        self.assertEqual(self.win.act_dat_edit.text(), before)
        self.assertTrue(any(
            "no act.dat found inside" in e
            for e in self.win._last_input_errors),
            self.win._last_input_errors)


if __name__ == "__main__":
    unittest.main()
