"""Tests for app/archive_input.py (.zip/.7z input).

Covers the 2026-12-09 feature: pickers accept archives, the
archive is extracted to LOCAL scratch under the app cache,
the source archive is only read (its hash must not change),
and bad archives fail with a plain ArchiveError -- never a
traceback, never a partial extraction left behind.

Run with the family build venv's python (it carries py7zr):

    ~/workspace/recomp-tools-gui/.venv/bin/python \
        -m unittest tests.test_archive_input
"""
import hashlib
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="resigner-archive-test-")
os.environ["PS3RESIGN_GUI_DATA_DIR"] = str(
    Path(_TMP) / "data")

sys.path.insert(
    0, str(Path(__file__).resolve().parent.parent
           / "src" / "PS3XploitResignerGUI" / "app"))

import archive_input  # noqa: E402
from resigner_engine import CACHE_DIR  # noqa: E402

try:
    import py7zr
except ImportError:
    py7zr = None

RAP_A = b"A" * 16
RAP_B = b"B" * 16
RAP_C = b"C" * 16
ACT = b"D" * 4152
IDPS = bytes(range(16))


def _sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _make_zip(path, members):
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)


def _make_7z(path, members):
    with py7zr.SevenZipFile(path, "w") as sz:
        for name, data in members.items():
            sz.writestr(data, name)


class ArchiveInputTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(
            prefix="case-", dir=_TMP))
        # A folder OUTSIDE the app data dir, standing in
        # for a mounted network share: archives are picked
        # from here but must be unpacked under the cache.
        self.share = self.dir / "fake-share"
        self.share.mkdir()
        self.z = self.share / "raps.zip"
        _make_zip(self.z, {
            "UP0001-DUMMY00001_00-0000000000000000.rap": RAP_A,
            "nested/EP0002-DUMMY00002_00-0000000000000000.rap":
                RAP_B,
            "readme.txt": b"not a rap",
        })
        self.console_zip = self.share / "console.zip"
        _make_zip(self.console_zip, {
            "console/act.dat": ACT,
            "console/idps.hex": IDPS,
        })
        self.empty_zip = self.share / "empty.zip"
        _make_zip(self.empty_zip, {"notes.txt": b"nothing"})
        self.corrupt_zip = self.share / "corrupt.zip"
        self.corrupt_zip.write_bytes(b"PK?? not really" * 64)
        self.slip_zip = self.share / "slip.zip"
        _make_zip(self.slip_zip, {"../evil.rap": RAP_A})
        if py7zr is not None:
            self.sz = self.share / "raps.7z"
            _make_7z(self.sz, {
                "UP0003-DUMMY00003_00-0000000000000000.rap":
                    RAP_C,
            })
        self.hashes = {
            p: _sha256(p) for p in
            [self.z, self.console_zip, self.empty_zip,
             self.corrupt_zip, self.slip_zip]
            + ([self.sz] if py7zr is not None else [])}

    def tearDown(self):
        for p, h in self.hashes.items():
            self.assertEqual(
                _sha256(p), h,
                "source archive was modified: %s" % p)

    def test_zip_extracts_to_local_scratch(self):
        dest = archive_input.extract_archive(self.z)
        self.assertTrue(
            str(dest).startswith(
                str(CACHE_DIR / "archive-scratch")),
            "extraction did not land in the local cache: %s"
            % dest)
        self.assertFalse(
            str(dest).startswith(str(self.share)))
        raps = archive_input.find_files(dest, ".rap")
        self.assertEqual(
            {p.name: p.read_bytes() for p in raps},
            {"UP0001-DUMMY00001_00-0000000000000000.rap":
                 RAP_A,
             "EP0002-DUMMY00002_00-0000000000000000.rap":
                 RAP_B})

    @unittest.skipIf(py7zr is None, "py7zr not available")
    def test_7z_extracts_to_local_scratch(self):
        dest = archive_input.extract_archive(self.sz)
        self.assertTrue(
            str(dest).startswith(
                str(CACHE_DIR / "archive-scratch")))
        raps = archive_input.find_files(dest, ".rap")
        self.assertEqual(len(raps), 1)
        self.assertEqual(raps[0].read_bytes(), RAP_C)

    def test_console_files_resolve_from_archive(self):
        dest = archive_input.extract_archive(self.console_zip)
        act = archive_input.find_named(dest, "act.dat")
        idps = archive_input.find_named(dest, "idps.hex")
        self.assertEqual(len(act), 1)
        self.assertEqual(len(idps), 1)
        self.assertEqual(act[0].read_bytes(), ACT)
        self.assertEqual(idps[0].read_bytes(), IDPS)

    def test_archive_with_no_matching_files(self):
        dest = archive_input.extract_archive(self.empty_zip)
        self.assertEqual(
            archive_input.find_files(dest, ".rap"), [])
        self.assertEqual(
            archive_input.find_named(dest, "act.dat"), [])

    def test_corrupt_archive_is_a_plain_error(self):
        before = set((CACHE_DIR / "archive-scratch").glob("*")) \
            if (CACHE_DIR / "archive-scratch").exists() \
            else set()
        with self.assertRaises(archive_input.ArchiveError) \
                as cm:
            archive_input.extract_archive(self.corrupt_zip)
        self.assertIn("could not extract", str(cm.exception))
        after = set((CACHE_DIR / "archive-scratch").glob("*")) \
            if (CACHE_DIR / "archive-scratch").exists() \
            else set()
        self.assertEqual(before, after,
                         "partial extraction left behind")

    def test_zip_slip_is_refused(self):
        with self.assertRaises(archive_input.ArchiveError) \
                as cm:
            archive_input.extract_archive(self.slip_zip)
        self.assertIn("unsafe path", str(cm.exception))
        self.assertFalse((self.share / "evil.rap").exists())
        self.assertFalse(
            (Path(_TMP) / "evil.rap").exists())


if __name__ == "__main__":
    unittest.main()
