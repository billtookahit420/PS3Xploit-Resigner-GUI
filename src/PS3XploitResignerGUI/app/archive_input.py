"""Archive input for the PS3Xploit Resigner GUI (.zip / .7z).

Duane's library is archived as much as it is loose: the .rap
files for a game may sit inside a .zip or .7z -- very often in
a folder on a network share -- instead of lying around as
loose files. The pickers therefore accept archives next to the
loose files (added 2026-12-09, Duane's ask). An archive is
extracted to a LOCAL scratch folder under the app's cache
(cache/archive-scratch/); the source archive is only ever
read, never modified, and extraction NEVER happens beside it,
so an archive picked from a mounted share is unpacked onto
local disk, not back onto the share. The queue and the
console-file fields then point at the extracted files exactly
as if the loose files had been picked.

This mirrors the sibling converter apps' archive handling
(PopFE's popfe_engine.extract_archive, Recomp Tools'
discarchive.py): .zip is stdlib (zipfile, member by member
with a zip-slip guard); .7z uses py7zr (bundled with the app
packages and listed in requirements.txt), with the system
7z tool as a fallback when py7zr is missing. Password-
protected archives are not supported.

Scratch folders live for the whole session and beyond (queue
entries point into them, and the queue is restored across
relaunches); the whole archive-scratch folder can be deleted
by hand whenever the app is closed.
"""
import hashlib
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

from resigner_engine import CACHE_DIR

ARCHIVE_EXTS = {".zip", ".7z"}


class ArchiveError(Exception):
    """A user-readable archive problem (corrupt file, no
    matching files, unsupported form). The GUI shows the
    message as-is; it never carries a traceback."""


def is_archive(path):
    return Path(path).suffix.lower() in ARCHIVE_EXTS


def _extract_zip(archive, dest):
    """Extract a .zip member by member, refusing any member
    whose path would escape the destination (zip-slip)."""
    dest = Path(dest).resolve()
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            target = (dest / info.filename).resolve()
            if target != dest and dest not in target.parents:
                raise ArchiveError(
                    "unsafe path inside the zip: %s"
                    % info.filename)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, \
                        open(target, "wb") as out:
                    shutil.copyfileobj(src, out)


def _extract_7z(archive, dest):
    try:
        import py7zr
    except ImportError:
        py7zr = None
    if py7zr is not None:
        with py7zr.SevenZipFile(archive, "r") as sz:
            sz.extractall(path=str(dest))
        return
    tool = shutil.which("7z") or shutil.which("7za") \
        or shutil.which("7zr")
    if tool is None:
        raise ArchiveError(
            "cannot open .7z archives: the py7zr package is "
            "not installed and no 7z tool was found (py7zr "
            "is bundled with the app packages and listed in "
            "requirements.txt for source installs)")
    proc = subprocess.run(
        [tool, "x", "-y", "-o%s" % dest, str(archive)],
        capture_output=True, text=True)
    if proc.returncode != 0:
        out = (proc.stdout or proc.stderr or "").strip()
        last = out.splitlines()[-1] if out else "unknown error"
        raise ArchiveError(
            "the 7z tool could not extract %s (%s)"
            % (Path(archive).name, last))


def extract_archive(archive, log=None):
    """Extract one .zip/.7z into a fresh folder under the
    LOCAL cache (cache/archive-scratch/) and return that
    folder. Raises ArchiveError with a user-readable message
    on any failure (and removes the partial extraction). The
    source archive is only ever read."""
    archive = Path(archive)
    scratch = CACHE_DIR / "archive-scratch"
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_",
                  archive.stem) or "archive"
    tag = hashlib.md5(
        str(archive).encode("utf-8")).hexdigest()[:8]
    dest = scratch / ("%s-%s" % (stem, tag))
    n = 2
    while dest.exists():
        dest = scratch / ("%s-%s-%d" % (stem, tag, n))
        n += 1
    dest.mkdir(parents=True)
    if log is not None:
        log("Extracting %s to local scratch %s ..."
            % (archive.name, dest))
    try:
        if archive.suffix.lower() == ".zip":
            _extract_zip(archive, dest)
        elif archive.suffix.lower() == ".7z":
            _extract_7z(archive, dest)
        else:
            raise ArchiveError(
                "%s is not a .zip or .7z archive"
                % archive.name)
    except ArchiveError:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    except Exception as e:  # noqa: BLE001
        shutil.rmtree(dest, ignore_errors=True)
        raise ArchiveError(
            "could not extract %s (%s: %s) -- the archive "
            "may be corrupt. Password-protected archives "
            "are not supported."
            % (archive.name, type(e).__name__, e)) from e
    return dest


def find_files(root, ext):
    """Every file with extension `ext` (e.g. ".rap") under
    `root`, at any depth, sorted."""
    return sorted(
        p for p in Path(root).rglob("*")
        if p.is_file() and p.suffix.lower() == ext.lower())


def find_named(root, filename):
    """Every file named `filename` (case-insensitive) under
    `root`, at any depth, sorted."""
    want = filename.lower()
    return sorted(
        p for p in Path(root).rglob("*")
        if p.is_file() and p.name.lower() == want)
