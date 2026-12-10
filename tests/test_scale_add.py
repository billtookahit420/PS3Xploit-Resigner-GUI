"""Scale regression test for the queue add path.

Duane's field freeze (2026-12-10): adding his real folder
of 29,466 .rap files froze the window for minutes. The add
loop was O(n^2) twice over (full-queue duplicate rescan
per file + full state save per row). This test adds a few
thousand files and asserts they all land, duplicates are
still refused on a re-add, and the whole thing completes
in seconds -- if the quadratic behavior ever comes back,
the elapsed-time assert fails loudly.
Run with the venv python, QT_QPA_PLATFORM=offscreen.
"""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# resigner_engine resolves DATA_DIR from this variable at
# import time, so it must be set before main is imported --
# and this process gets its own throwaway data dir.
os.environ["PS3RESIGN_GUI_DATA_DIR"] = tempfile.mkdtemp(
    prefix="scale-test-data-")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent
                       / "src" / "PS3XploitResignerGUI" / "app"))

from PySide6.QtWidgets import QApplication  # noqa: E402

import main as gui_main  # noqa: E402

_app = QApplication.instance() or QApplication(sys.argv)

N = 3000
TIME_BUDGET_S = 20.0


class ScaleAddTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.win = gui_main.MainWindow()
        # The window restores the queue saved by any earlier
        # window in this process; start each test empty.
        self.win.rap_entries.clear()
        self.win.rap_table.setRowCount(0)
        folder = Path(self._tmp.name) / "raps"
        folder.mkdir()
        self.paths = []
        for i in range(N):
            p = folder / ("UP0001-TEST%05d_00-%016d.rap"
                          % (i, i))
            p.write_bytes(b"R" * 16)
            self.paths.append(str(p))

    def tearDown(self):
        self.win.close()
        self.win.deleteLater()
        self._tmp.cleanup()

    def test_bulk_add_is_fast_and_complete(self):
        t0 = time.time()
        added = self.win.add_paths("rap", self.paths)
        elapsed = time.time() - t0
        self.assertEqual(added, N)
        self.assertEqual(self.win.rap_table.rowCount(), N)
        self.assertLess(
            elapsed, TIME_BUDGET_S,
            "adding %d files took %.1fs -- the quadratic "
            "add path may be back" % (N, elapsed))

    def test_readd_is_all_duplicates(self):
        self.assertEqual(
            self.win.add_paths("rap", self.paths), N)
        self.assertEqual(
            self.win.add_paths("rap", self.paths), 0)
        self.assertEqual(self.win.rap_table.rowCount(), N)


if __name__ == "__main__":
    unittest.main(verbosity=2)
