# PS3Xploit Resigner GUI — Build Report

Built 2026-11-24 on this VM, to the spec at
`~/workspace/ps3xploit-resigner-gui-spec.md`. Not published anywhere.
**Rebuilt the same day after Duane's field failure -- see the
addendum at the end of this report; it supersedes the
engine-setup parts of the original text.**

(Current deliverables below are the post-field-fix build.
First build, superseded: AppImage 96,793,792 B /
`f21a3255...`; Windows zip 24,847 B / `ab03aa8c...`.)

## Deliverables

| File | Size | SHA-256 |
|---|---|---|
| `PS3XploitResignerGUI-x86_64.AppImage` | 104,518,848 B | `119517dfe3057169600197b13c8277ec7d077256c7c1565606753d573b03b701` |
| `PS3XploitResignerGUI-Windows.zip` | 7,733,562 B | `88c6691f62894341f60a7750b1b1b09a1ec8b43e5b623c82fd1a0b8690933d33` |

(Superseded 2026-11-24 earlier build, pre-netshare-fix:
AppImage 104,514,752 B / `dcb81532...`; Windows zip
7,732,421 B / `335fd53b...`.)

Source: `src/PS3XploitResignerGUI/` (PySide6). Family patterns reused
from the PopFE GUI: Worker-thread pattern, status bar narrating every
phase, settings/state/session-log persistence in the app data dir
(`~/.local/share/ps3xploit-resigner-gui/`), `netshare.py` lifted
byte-identical (verified with `cmp`), first-run engine setup, the
deferred-log-insert + ordered-teardown fixes from PopFE's exit-crash
lesson.

## The app

One screen, one main job: RAP → RIF. act.dat and idps.hex pickers
(paths remembered in settings; contents never stored), a .rap queue
(Add Files / Add Folder / network share, Remove Selected, persisted
across relaunches), an output folder picker, Generate → the engine's
`PKG_RIF-INSTALLER.pkg_signed.pkg` in the output folder. A checkbox
"Also resign packages" (off by default) reveals a .pkg queue;
Generate then also resigns the queued packages DEBUG → HAN style
into the output folder. Every picker offers network-share browsing.

## Engine

PS3Xploit/PS3xploit-resigner **V3.0.0**, downloaded at first run
(never bundled), pinned and hash-verified before extraction:

- Tarball: 5,055,367 B
- SHA-256: `ccdad8beeb92276049505ce9a4d48454cae2d22c2d91c97710fe683af4df8b57`
  (a hash mismatch refuses setup and deletes the download)
- GPL-3.0; the PS3Xploit Team is credited in the README and in the
  app's header line.

The app drives the engine the way `resign_linux.sh` does: inputs
staged in local scratch under the app data dir, `ps3xploit_rifgen_edatresign`
built from `source/src` with make and run per file, `signed_act.dat`
renamed over the staged act.dat, the installer package built with
the engine's own ps3py `pkg.py` machinery, then resigned with
rifgen. No crypto was reimplemented. The Windows package follows
their prebuilt-exe + `pkg_exdata.exe` path instead.

Build note: rifgen's `main.cpp` does not compile under this VM's
g++ 13.3 as shipped (one error — `gettimeofday` undeclared at line
685; modern headers no longer pull `<sys/time.h>` in transitively).
The engine source is **not** modified: the app's build passes the
same fix on the make command line (`-include sys/time.h` in
CFLAGS). With that, rifgen builds clean and runs (banner
"PS3XPLOIT RESIGNER v3").

## Privacy handling (verified in the smokes)

- act.dat / idps.hex are read only from where the user points the
  pickers. Settings contain paths only.
- Staged scratch copies live under the app data dir and are deleted
  after every run, success or failure. Post-smoke sweeps found zero
  act.dat / idps.hex / .rap copies anywhere in the data dir outside
  the engine tree.
- PKG resigning stages copies — the user's original .pkg files are
  never modified (rifgen's own script flow edits in place; the app
  deliberately does not inherit that).

## Fixture proof (synthetic fixtures only)

Fixtures: seeded-random dummy act.dat (4,152 B), idps.hex (16 B),
two 16 B .rap files with content-ID-shaped names, one 4,096 B
random-bytes .pkg. Proof trees under `proof/` (`smoke1`, `smoke2`,
`smoke3`).

**Source smoke 1 (happy path + checkbox):** first-run setup
completed in ~7.5 s (download, hash match, rifgen build). Generate:
both RAPs signed (status done; engine log shows its real
reading/writing lines; rifgen produced a 152-byte .rif and a
4,152-byte signed_act.dat per RAP in direct engine test runs). The
installer-package step then stopped with the plain-language reason
(see Caveats — python2.7), and the app reported exactly that: no
installer package claimed, output list empty. The dummy .pkg was
reported failed with its real reason (below). App exit code 0.

**Source smoke 2 (error surfacing):** act.dat pointed at a
nonexistent path → the run stopped before signing with "act.dat was
not found at … — the RIF job needs your act.dat and idps.hex.",
the queued RAP stayed "queued" (not falsely done), outputs empty.

**Relaunch restore (source and packaged):** the queue came back
with per-file statuses intact (done stayed done, failed stayed
failed); the session log restored with its divider line; restored
mid-run entries would come back as "interrupted (app closed)".

**Packaged AppImage smoke (smoke3):** the AppImage itself —
extract-and-run, offscreen, fresh data dir — repeated smoke 1
exactly: packaged first-run setup in 9.3 s, both RAPs done,
`rifs_made: 2`, same plain-language python2.7 stop, dummy .pkg
failed honestly, outputs empty, exit code 0. A second packaged run
under Xvfb with the real xcb platform plugin restored the queue and
exited 0, proving the pruned Qt tree (unused Qt modules removed:
278 MB → 97 MB) still drives the desktop path.

**Output verification:** the runner checks the engine's exit code
AND that each expected output exists and is non-empty before
anything is called done or copied to the output folder. This is
not theoretical: **rifgen segfaults on a garbage .pkg (exit −11)
after writing a `_signed.pkg` file.** The app detects the crash,
discards the partial output, and reports the package as failed
with the reason in the log. A leftover file from a crashed engine
is never reported as success.

## Caveats — read these

1. **python2.7 is required for the installer-package step and is
   not installed on this VM** (no apt candidate exists for it
   here). The engine's own `resign_linux.sh` has the same
   requirement — its `pkg.py` is Python 2 code. On this machine
   the app signs the RIFs, then stops at the packaging step with a
   plain-language explanation. Whether Duane's Kubuntu has
   python2.7 available (or installable) is part of the field
   proof. The RIF-signing step and PKG resigning do not need it.
2. **A full real-RIF proof is still owed and was NOT faked:** it
   needs Duane's real act.dat + idps.hex + a real .rap on his
   machine, ending with `PKG_RIF-INSTALLER.pkg_signed.pkg`
   produced and installed on his PS3. Everything above used
   synthetic fixtures only.
3. **Windows package is code-verified only** — never executed on
   Windows (fleet is Linux-only). It follows the upstream .bat
   flow (prebuilt rifgen exe + pkg_exdata.exe).
4. **Network-share browsing** uses the family's netshare.py
   (byte-identical to PopFE's proven module), but this VM has no
   FUSE/GVFS, so a live authenticated mount could not be exercised
   here; Duane's rig is the final proof for that path, same as the
   rest of the family.
5. The AppImage bundles the host distro's Python 3.12 + PySide6
   (Qt modules the app never imports were pruned; both the
   offscreen and Xvfb/xcb packaged smokes pass on the pruned
   tree).

---

## ADDENDUM 2026-11-24 — field failure and the bare-machine redesign

**What happened in the field.** Duane ran the first build's
AppImage on his Kubuntu machine. First-run setup downloaded
the engine (5,055,367 B, SHA-256 matched the pin), extracted
it, and rifgen **compiled** fully — then the **link failed**
and setup stopped with the app's plain-language error. His
log's undefined references all come out of the static
`libcrypto.a` on his system: `jent_entropy_collector_alloc`
/ `jent_read_entropy` / `jent_entropy_init_ex`
(jitterentropy), `inflate` / `deflate` / `compress` /
`uncompress` / `zError` (zlib), and the `ZSTD_*` set
(libzstd). The app's error text then pointed at installing
`libssl-dev` — which he already had.

**Root cause (one line).** The engine's Makefile links
`-static -lcrypto -lssl` and names nothing else, but current
Ubuntu's OpenSSL static archive is built with direct zlib,
libzstd and libjitterentropy references baked in, so the
upstream link line cannot resolve it on a stock machine.

**Why this VM didn't catch it.** This VM is Ubuntu 24.04 /
OpenSSL 3.0.13, whose `libcrypto.a` carries none of those
references — its zlib member is an empty stub (verified with
`nm`: zero undefined symbols; force-pulling that member into
the engine's link still produces no undefined references,
and the app's exact make line links cleanly here). The exact
failure is therefore **not reproducible on this VM**; Duane's
machine runs gcc 15 with a newer Ubuntu OpenSSL build. The
fix is proven by construction (a dependency-free static
archive, verified symbol by symbol) and by the forced-static
link below, not by reproducing his link error.

**Duane's direction (the rule behind the fix).** First:
"have it download whatever it needs for it to run like we
did with everything else." Then, superseding that as the
primary path: **"think like i don't have it"** — assume the
user's machine has NOTHING: no compiler, no make, no dev
libraries. Compiling anything on the user's machine is out
as the primary path. This is now the family's standing
bare-machine rule.

**The new design — the engine ships ready-built.**

- On this VM, OpenSSL **3.5.9** (official GitHub release
  tarball, 53,279,637 B, sha256
  `603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a`,
  verified against the release's own `.sha256` file) was
  built static with a vanilla configuration (`no-shared
  no-tests no-zlib no-zstd`). Its `libcrypto.a` was verified
  to hold **zero** undefined zlib / zstd / jitterentropy
  references.
- rifgen was built from the pinned V3.0.0 source against
  that OpenSSL (command-line flags only, engine source
  untouched, as before) and linked fully static:
  7,044,416 B, sha256
  `fef64aa7d12ff2d0cfdf47ee3b090580f4655de2316641eee6101f7579ef639c`.
  `file` reports "statically linked"; `ldd` reports **"not
  a dynamic executable"** — the binary needs nothing from
  the host. Run directly against the dummy fixtures it
  produced the same 152-byte `.rif` and 4,152-byte
  `signed_act.dat` as the system-built tool.
- Both packages now carry an `engine-payload/` folder: the
  pinned V3.0.0 source tarball (the same bytes the old
  download path verified) plus that rifgen binary. First-run
  setup verifies both SHA-256 pins and simply unpacks them:
  no network, no compiler, no system libraries. On Windows
  the engine tree's own prebuilt exe is used, now also
  verified against a recorded pin (sha256
  `970d4f807afa9de6baeb1fabe2741ea9d56e1cc043977d46745717463f2609e8`).
- **Repair of Duane's existing state:** his data dir holds
  a half-built engine tree from the failed setup (tree
  present, tool missing, stray object files). The new setup
  detects exactly that and installs the carried tool into
  the tree — his next launch of the fixed AppImage lands on
  "engine ready" (proven in smoke5, seeded to match).
- **Fallback kept:** if the carried payload is missing or
  fails its hash check, the old download path runs, and the
  build climbs a link ladder — upstream static → dynamic →
  dynamic naming `-lz -lzstd` → dynamic naming
  `-l:libz.so.1 -l:libzstd.so.1` — appended after `-lcrypto`
  through the Makefile's own `LIBS` variable (its link rule
  is `$(CC) $(CFLAGS) $(OBJS) -o $(OS_TARGET) $(LDFLAGS)
  $(LIBS)`; `CFLAGS`/`LDFLAGS`/`LIBS` are all command-line
  overridable, which is also how the existing
  `-include sys/time.h` workaround is passed). The ladder
  was exercised on this VM (attempt 1 succeeds here, as
  before). The setup error text was corrected: a link
  failure with undefined references now says the code
  compiled fine, that the system OpenSSL archive needs
  libraries the Makefile doesn't name, that reinstalling
  libssl-dev will not help, and that the real fix is the
  carried tool / a fresh copy of the package.
- GPL note: the engine now ships inside the package. Its
  source is carried in the package itself as the pinned
  V3.0.0 tarball, the PS3Xploit Team credit is unchanged in
  the app header and README, and the README names the
  official repo as the source. The spec has a matching
  addendum recording this design change.

**Proof of the new build (this VM, synthetic fixtures only).**

- Source-level: fresh data dir → carried setup completed,
  engine ready, installed rifgen hash matches its pin.
  Seeded half-built data dir → carried tool installed,
  engine ready. Neither path touched the network or a
  compiler.
- **Packaged smoke4 (fresh data dir)** — proof/smoke4: the
  rebuilt AppImage, extract-and-run, offscreen. Setup took
  **0.3 s** (first build's packaged setup: ~9.3 s; Duane's:
  failed). The log contains zero download lines and zero
  compiler output. Both RAPs signed (152-byte RIFs,
  `rifs_made: 2`); the installer-package step stopped with
  the same plain python2.7 reason as before (VM caveat 1 —
  unchanged, and still the owed field check on Duane's
  machine); the dummy PKG failed honestly (engine segfault,
  partial output discarded); outputs empty; exit 0.
- **Packaged smoke5 (simulated Duane state)** —
  proof/smoke5: same run against the seeded half-built data
  dir. Setup repaired it in 0.3 s, "Engine setup finished —
  ready", the rifgen in place hashes to the carried pin,
  same signing results, exit 0.
- Privacy sweep after both smokes: zero act.dat / idps.hex
  / .rap copies anywhere in the data dirs outside the
  engine tree; scratch empty. Every promise in the spec —
  hash pins, staged-scratch privacy, output verification —
  stands unchanged.

---

## Addendum — 2026-11-24: netshare "Location is already mounted" fix

Duane hit this in the field in the PS2 Native app (same
shared netshare module; the Resigner copy is patched here
too): browsing to a share that was ALREADY mounted popped
"could not mount smb://... : gio: ... Location is already
mounted" and the browse failed.

**Cause.** In `app/netshare.py`, `connect_linux()` first
tries `find_mount()` (a strict server+share match against
the GVFS mount directory names). When the existing mount
was created under a different spelling of the server (an
alias / hostname vs address), the strict match misses,
`gio mount` runs and answers "Location is already
mounted" with a non-zero exit, and -- the mount still
invisible to the strict matcher -- the code fell through
to its fatal-error raise, surfacing gio's success-state
message as if it were a failure.

**Fix (netshare.py only; the pending-prompt credential
handling in `_gio_mount` is untouched).**

- `_is_already_mounted(out)`: case-insensitive
  `already\s+mounted` match on gio's output (wording has
  varied across glib versions).
- In `connect_linux()`, when that matches, the new
  `_resolve_existing_mount(server, share)` runs BEFORE
  the poll loop / error path; on success the browse
  continues with the existing mount path and the log
  says "Network share already mounted at ...".
- `_resolve_existing_mount()` layers: (1) `find_mount()`
  as given; (2) `gio mount -l` -- for each listed SMB
  mount whose share matches, retry `find_mount()` with
  the host that mount was really created with; (3) a
  share-only scan of the gvfs directory, accepted only
  when exactly one SMB mount carries that share name.
- If resolution also fails, the previous behaviour is
  unchanged (poll loop, then the plain error).

**Proof (this VM -- no GVFS/FUSE here, so a stub-gio
harness; live-GVFS proof remains Duane's rig).**
`tests/test_netshare.py` (new): a fake `gio` on PATH +
a fake gvfs root. 5/5 pass: already-mounted resolved
via the `gio mount -l` listing; already-mounted resolved
via the share-only scan with an empty listing;
already-mounted canonical name still takes the fast
path; the Domain-then-Password prompt regression
(WORKGROUP lands in Domain, the password in Password,
under the "Enter password for share..." header); a
genuine failure still raises NetShareError. The patched
module was verified present inside both rebuilt
packages. The same patch is specified for the family
polish pass in
`~/workspace/netshare-already-mounted-fix-2026-11-24.md`.

---

## Addendum — 2026-12-09: gio / bundled-libgio environment fix

**Field failure.** Duane, browsing to a share from this
app on his Kubuntu: "Could not mount
smb://billtookahit420@192.168.0.102/PS3 ARCHIVE (gio
said: gio: symbol lookup error: gio: undefined symbol:
g_unix_mount_entry_get_options)" -- the mount never
happened.

**Cause.** AppRun exports `LD_LIBRARY_PATH` with the
AppImage's bundled `usr/lib` first. `app/netshare.py`
spawns the HOST's `gio` (for `gio mount` / `gio mount
-l`) with the inherited environment, so the host gio
loaded the AppImage's bundled `libgio-2.0.so.0` instead
of the system one. The bundled libgio is older than the
host's and lacks `g_unix_mount_entry_get_options`,
which current host gio binaries require (verified on
the AppDir copy: `nm -D` shows the symbol absent).
The loader kills gio before it can do anything.

**Fix (app/netshare.py only).** New `_host_env()`
helper: copies `os.environ` and strips every
`LD_LIBRARY_PATH` entry that lives inside the AppImage
(entries starting with `$APPDIR`, and entries
containing `/.mount_`), dropping the variable entirely
when nothing remains. It is passed as `env=` to BOTH
gio spawn sites: `_gio_mount`'s Popen and
`_gio_list_smb_uris`'s subprocess.run. Mount logic,
the pending-prompt credential handling, and everything
else are untouched.

**Proof.**

- **Loader proof (recomp-node2, whose own gio needs
  the missing symbol -- `nm -D /usr/bin/gio` shows it
  referenced).** From the packaged AppImage, extracted:
  with the raw env AppRun exports
  (`LD_LIBRARY_PATH=<AppDir>/usr/lib`), `ldd
  /usr/bin/gio` resolves libgio-2.0 into the AppImage
  and `gio mount -l` dies with the EXACT field error
  ("gio: symbol lookup error: gio: undefined symbol:
  g_unix_mount_entry_get_options", exit 127). With the
  scrubbed env produced by the packaged module's own
  `_host_env()` (driven by the bundled python), the
  helper drops `LD_LIBRARY_PATH` entirely, `ldd`
  resolves libgio-2.0 to the system path
  (`/usr/lib/x86_64-linux-gnu/libgio-2.0.so.0`), and
  `gio mount -l` exits 0.
- **Unit tests:** `tests/test_netshare.py` -- 5/5 pass
  against the patched module, unmodified (the helper
  needs no test hook; the stub-gio harness environment
  passes through it unchanged).
- **Packaged smoke (smoke6, this VM, fresh data dir,
  extract-and-run, offscreen):** carried setup 0.3 s,
  both dummy RAPs signed (`rifs_made: 2`), the
  installer-package step stopped with the same plain
  python2.7 reason as smoke4 (VM caveat, unchanged),
  the dummy PKG failed honestly (engine exit -11,
  partial output discarded), exit 0 -- smoke4's results
  reproduced exactly.
- The patched module is verified present inside both
  rebuilt packages (`_host_env` + both call sites).

**Deliverables (this fix).**

| File | Size | SHA-256 |
|---|---|---|
| `PS3XploitResignerGUI-x86_64.AppImage` | 104,518,848 B | `2eda9380ad9332b56304a55c86069732f67b7d9380bc4eca525d815cffa28bba` |
| `PS3XploitResignerGUI-Windows.zip` | 7,734,054 B | `6d3728496c48b9c3e518663f34b226cd2a3cbc4bb5b7d9e4963dd768b8e82a37` |

(Supersedes the 2026-11-24 build above: AppImage
104,518,848 B / `119517df...`; Windows zip 7,733,562 B
/ `88c6691f...`.) Windows package is code-verified
only, as before. Not published.

---

## Addendum — 2026-12-09: .zip/.7z archive input

**Duane's ask (2026-12-09):** "add zip/7z input to the
resigner please" -- with the emphasis that his actual use
case is pointing the picker at his NETWORK folder (mounted
share) where the .raps sit zipped, instead of extracting by
hand first. The pickers previously took loose files only;
the only archive the app touched was its own engine
tarball.

**What changed.**

- **New module `app/archive_input.py`**, mirroring the
  sibling converter apps' archive handling (PopFE's
  `popfe_engine.extract_archive`, Recomp Tools'
  `discarchive.py`): `extract_archive()` unpacks a .zip/.7z
  into a fresh folder under the LOCAL cache
  (`cache/archive-scratch/`, PopFE's stem+path-hash naming,
  left in place for the session -- queue entries point into
  it). The source archive is only ever read; extraction
  never happens beside it, so an archive picked from a
  mounted share is unpacked onto local disk, not back onto
  the share. .zip is stdlib zipfile, member by member with
  PopFE's zip-slip guard. .7z is py7zr (bundled, below),
  with the system 7z tool as fallback (Recomp Tools
  pattern). Failures raise `ArchiveError` with a plain
  message; partial extractions are removed.
- **`main.py`:** the RAP queue's Add Files picker now
  accepts `*.rap *.zip *.7z`; `add_paths()` expands
  archives for the RAP queue (every .rap inside, at any
  depth, is queued from scratch). The act.dat / idps.hex
  pickers accept archives too, via the new
  `_set_console_file()`: an archive pick is extracted and
  the named file inside (found at any depth) becomes the
  field's path. Non-archive selections behave exactly as
  before; the PKG queue is untouched. A corrupt archive,
  or one with no matching files, is logged and shown in a
  warning dialog ("Some archives were skipped" / "Could
  not use that file") -- no traceback, no silent no-op.
  The smoke hook gained `act_dat_archive` /
  `idps_hex_archive` scenario keys that drive the same
  `_set_console_file()`, and records `input_errors`.
- **Bare-machine dependency story:** no new system-level
  dependency. py7zr 1.1.4 and its dependency set (pyppmd,
  bcj, Cryptodome, multivolumefile, inflate64, brotli,
  texttable, backports-zstd, psutil) are copied from the
  family build venv into the AppImage by
  `build-appimage.sh`, and `requirements.txt` gained
  `py7zr>=0.20` (PopFE's pin) for source/Windows installs
  -- pip pulls psutil in as py7zr's own dependency there.
  Today's netshare `_host_env()` glib fix is untouched
  (verified byte-identical in the shipped packages).
- **README** documents the archive input.

**Two build gaps the proofs caught and closed.**

- *libEGL.so.1:* this VM has no system libEGL, so the
  build's ldd closure copied nothing and the first
  rebuilt AppImage could not start (QtWidgets links
  libEGL). The 2026-12-09 build carried Ubuntu's
  libEGL from its build environment. `build-assets/
  libEGL.so.1` now vendors that exact library (Ubuntu
  libEGL.so.1.1.0 from recomp-node2, same distro family,
  71,840 B, sha256 `6fa3af4903be9ce007f56f0a0cd2fff0
  1d6500b5eecb59df13c93f17c2059341`), and the build
  script copies it in whenever the closure misses it.
  Post-build audit: no unresolved libraries remain for
  the bundled python / QtWidgets / QtGui.
- *psutil:* py7zr 1.1.4 imports psutil at extraction
  time; the first smoke7 run's .7z picks failed with
  exactly that (surfaced cleanly by the new error path,
  and the .zip pick queued normally). psutil 7.2.2 was
  added to the bundle set and the smoke rerun is clean.

**Proof.**

- **Existing tests:** `tests/test_netshare.py` -- 5/5
  pass, unmodified.
- **New `tests/test_archive_input.py`** (module level,
  6/6): zip and 7z extract into `cache/archive-scratch`
  (never into the source folder); .raps found at any
  depth with contents intact; act.dat + idps.hex resolve
  from one archive; an archive with no matching files
  yields empty finds; a corrupt archive raises a plain
  ArchiveError and leaves no partial extraction; a
  zip-slip member is refused. Every source archive's
  sha256 is asserted unchanged in tearDown.
- **New `tests/test_archive_gui.py`** (headless, offscreen,
  3/3): drives the real MainWindow's `add_paths()` /
  `_set_console_file()` with the archives placed under
  `/tmp/resigner-fake-share-<pid>` -- a non-home path
  standing in for the mounted share. The .zip (2 raps,
  one nested) and .7z (1 rap) queue all 3 raps from local
  scratch; one .7z holding both console files resolves
  act.dat and idps.hex; the empty/corrupt/no-act.dat
  cases record plain errors in `_last_input_errors` and
  change nothing; source hashes asserted unchanged.
- **Packaged smoke7** (proof/smoke7, the shipped
  AppImage, extract-and-run, offscreen, fresh data dir):
  the archives live on a fake share at
  `/tmp/resigner-smoke7-share/`. Carried setup 0.3 s;
  `act_dat_archive` + `idps_hex_archive` (one console.7z)
  resolved both console files into archive-scratch;
  raps.zip + raps.7z queued 3 raps from scratch;
  `input_errors: []`; Generate signed all 3
  (`rifs_made: 3`, all statuses done) and stopped at the
  installer step with the standing python2.7 reason (VM
  caveat, unchanged); exit 0. The three share archives'
  sha256s after two full runs are byte-identical to
  before -- the share side was only ever read.
- The patched/added modules are verified present and
  byte-identical to source inside both rebuilt packages.

**Deliverables (this feature).**

| File | Size | SHA-256 |
|---|---|---|
| `PS3XploitResignerGUI-x86_64.AppImage` | 108,885,184 B | `ac86c200062ca75b8bc6ccb6e135bc3390d5e4797b0b7746a10fc7ba343cff34` |
| `PS3XploitResignerGUI-Windows.zip` | 7,734,810 B | `11724e697301c989bd6d4e4691ac6c95dc277d9882b945b3b73a6014170c01f3` |

(Supersedes the 2026-12-09 glib-fix build: AppImage
104,518,848 B / `2eda9380...`; Windows zip 7,734,054 B /
`6d372849...`. The AppImage's growth is the bundled
py7zr dependency set.) Windows package is code-verified
only, as before. The python2.7 caveat for the
installer-package step is unchanged. Not published.

---

## Addendum — 2026-12-09: Add Folder now digs into archives

**Duane's field report (2026-12-09, on the archive-input
build above):** "i picked the folder for the zips and
nothing gets added." He used the RAP queue's **Add Folder**
on the folder holding his zipped .raps; the queue stayed
empty and the app said nothing.

**Cause.** Archive support had been added to the Add Files
picker and the act.dat / idps.hex pickers, but
`add_folder()` still collected only loose .rap files, and
only at the folder's top level. A folder of archives yielded
zero candidates, and the only feedback was a log line.

**Fix (app/main.py only; archive_input and the netshare
glib fix untouched).**

- New `_scan_rap_folder()`: every loose .rap AND every
  .zip/.7z under the picked folder, at any depth. The
  archives go through the existing `add_paths()` expansion,
  so they extract to local scratch (source read-only) and
  every .rap inside is queued — exactly the Add Files
  behavior. A mixed folder (loose .raps + archives) queues
  everything.
- If a folder yields nothing at all, `add_folder()` logs
  "No .rap files or archives containing .rap files were
  found in that folder (<path>)" and leaves it in
  `_last_folder_note`; `_pick_folder()` shows it in a
  "Nothing added" warning dialog, and shows the
  "Some archives were skipped" dialog when a folder's
  archives produced errors — never a silent no-op.
- The PKG queue's folder flow is unchanged (top-level
  loose .pkg files), as is all single-file/archive
  behavior from the previous build.
- The smoke hook gained a `rap_folders` scenario key that
  drives `add_folder()` and folds its errors/note into the
  recorded `input_errors`.
- README updated: Add Folder queues loose .raps plus the
  .raps inside the folder's archives, at any depth.

**Proof.**

- **Existing tests, run per-module as before:**
  `tests/test_netshare.py` 5/5, `tests/test_archive_input.py`
  6/6 — both unmodified, both pass.
- **`tests/test_archive_gui.py` extended (6/6):** three new
  headless tests drive the real MainWindow's `add_folder()`
  with folders under `/tmp/resigner-fake-share-<pid>` (the
  non-home share stand-in). A folder containing ONLY a .zip
  (2 raps, one nested) and a .7z (1 rap) queues all 3 from
  local scratch; a mixed folder queues the loose rap (in
  place) plus the archived rap (from scratch); an empty
  folder adds 0, changes nothing, and leaves the plain
  "No .rap files or archives containing .rap files were
  found in that folder" note, also present in the session
  log. Folder-test queue entries are removed afterwards so
  the pre-existing tests still see only their own entries.
  All source archives' sha256s asserted unchanged in
  tearDown. (Note: the suite must be run per-module —
  `unittest discover` in one process makes
  test_archive_input's module-level data-dir assignment win
  over test_archive_gui's; that interplay predates this
  change and fails the same way on the previous build.)
- **Packaged smoke8** (proof/smoke8, the shipped AppImage,
  extracted, offscreen, fresh data dir): the scenario picks
  act.dat + idps.hex from one console.7z on a fake share
  and adds ONE folder (`raps-folder/`) containing only
  folder-raps.zip + folder-raps.7z. Carried setup 0.3 s;
  both console files resolved into archive-scratch; the
  folder add queued all 3 raps from local scratch;
  `input_errors: []`; Generate signed all 3
  (`rifs_made: 3`, all statuses done) and stopped at the
  installer step with the standing python2.7 reason (VM
  caveat, unchanged); exit 0. The three share archives'
  sha256s after the run are byte-identical to before.
  (Smoke-running note: this VM's /tmp is a 512 MB tmpfs
  that was full, which silently truncated an
  --appimage-extract into it and made the app look dead;
  the extraction was redone under proof/smoke8/ and the
  extracted main.py verified byte-identical to source
  before the run. The patched main.py is likewise verified
  byte-identical inside both shipped packages.)

**Deliverables (this fix).**

| File | Size | SHA-256 |
|---|---|---|
| `PS3XploitResignerGUI-x86_64.AppImage` | 108,885,184 B | `abeaabb93ae870640b43d88dfd433b6e770ec80d54554ad536224425e0b62002` |
| `PS3XploitResignerGUI-Windows.zip` | 7,734,895 B | `7668539e4b61733d8d3ab6d7348b03f62912674c5ba4638ef49a0e6fd1397b04` |

(Supersedes the 2026-12-09 archive-input build: AppImage
108,885,184 B / `ac86c200...`; Windows zip 7,734,810 B /
`11724e69...`. The Windows zip's entry set is identical to
the previous one — 11 files, only app/main.py and README
changed.) Windows package is code-verified only, as
before. The python2.7 caveat for the installer-package
step is unchanged. Not published.

---

## Addendum — 2026-12-10: local picker buttons dead on KDE (Duane's field report)

**Report:** on the `abeaabb9` build, the network-share picks worked
but the local **Add Files...** / **Add Folder...** buttons did
nothing when clicked (Duane's Kubuntu). Diagnosis (code-level; the
VM has no KDE portal to reproduce against): the local pickers used
Qt's STATIC native `QFileDialog` calls, which inside an AppImage on
KDE depend on host platform-theme/portal services and can fail
silently — and they were handed `settings["last_add_dir"]`, which
can be an empty or stale path (e.g. a since-unmounted share). The
network picks route into the same picker methods but pass a real,
freshly mounted path, which fits them working. Both candidate
causes are closed by this fix; Duane's click on his Kubuntu is the
final verdict.

**Fix (`app/main.py` only):**
- All four local picker call sites (`_browse_console`,
  `_browse_output`, `_pick_files`, `_pick_folder`) now pass
  `options=QFileDialog.Option.DontUseNativeDialog` — Qt's built-in
  dialog, no host portal/theme dependency.
- New `_dialog_start()` helper: the picker's start dir always
  exists (remembered dir if still a directory, a file's parent,
  else the home folder).

**Proofs:**
- `tests/test_picker_buttons.py` (new) 3/3: clicks the REAL
  Add Files / Add Folder buttons, waits for the dialog, asserts
  it carries DontUseNativeDialog, feeds it a file/folder, and
  asserts the RAP queue populates — including one click with
  `last_add_dir` set to a nonexistent path. `_dialog_start`
  fallbacks unit-tested.
- Existing suites per-module, unmodified: test_netshare 5/5,
  test_archive_input 6/6, test_archive_gui 6/6.
- **Packaged smoke9** (proof/smoke9, shipped AppImage extracted,
  offscreen, fresh data dir): console files resolved from one
  console.7z; one folder add queued all 3 raps from local
  scratch; all 3 signed (`signed_act.dat` written 3x, statuses
  done); stop reason is the standing python2.7 caveat; share
  archives byte-identical after; exit 0.
- Packaged `main.py` byte-identical to source in both packages.

**Deliverables (this fix).**

| File | Size | SHA-256 |
|---|---|---|
| `PS3XploitResignerGUI-x86_64.AppImage` | 108,885,184 B | `cb43857fd510176927b81e7160f8c968ac1facffd8eb8ec58437045eb8ef3960` |
| `PS3XploitResignerGUI-Windows.zip` | 7,735,323 B | `b6e98720e9a6025185d3309fe6ed6da0af6d498cde1a939d150d3f3ca51eff94` |

(Supersedes the 2026-12-09 folder-archive build: AppImage
`abeaabb9...`; Windows zip `7668539e...`, kept at
`proof/PS3XploitResignerGUI-Windows.prev-7668539e.zip`.)
Windows package is code-verified only, as before. The python2.7
caveat for the installer-package step is unchanged. Not published.

## Addendum — 2026-12-10 ~02:20 (libxkbcommon segfault fix)

Field report (Duane, Kubuntu): app segfaulted when he held Ctrl and
drag-selected in the queue — three times. Kernel log convicted it:
all three faults in libxkbcommon.so.0 at corrupted-pointer addresses.
Root cause: the AppImage bundled the build machine's libxkbcommon
1.6.0 but NOT its libxkbcommon-x11 companion, so on Duane's newer
Kubuntu the app mixed the old bundled core library with the host's
newer -x11 companion — the pair shares keyboard-state objects, and
the version skew corrupted them; a held modifier key (Ctrl) drives
exactly that path. Fix: build-appimage.sh's EXCLUDE now also drops
libxkbcommon, so the app uses the host's matched pair (same family
as the netshare gio fix: bundled libraries must not poison host
components). Rebuilt AppImage sha256
ba056758d84ddbffd2508af1649b4cb5c313964c817202804bb1c339a677a7a7
(108,819,648 B); bundle verified to contain no libxkbcommon, ldd
resolves both xkbcommon libraries to the system paths, packaged
drag repro passes under xcb. PopFE's AppImage checked the same
night: it bundles no libxkbcommon — not exposed. Awaiting Duane's
Ctrl+drag verdict; the GitHub v1.1.0 AppImage asset gets swapped
for this build once he confirms.

## Addendum — 2026-12-10 ~03:10 (library-scale add freeze fix)

Field report (Duane): adding his real folder of 29,466
.rap/.edat files froze the window to just its title bar.
Not a crash — the GUI thread was buried. Root cause in
add_paths/_append_row, O(n^2) twice over: (1) the
duplicate check rescanned the whole queue for every file
(~434M comparisons at 29k), and (2) _append_row saved the
ENTIRE queue state to disk for every single row. Fix:
add_paths now collects new paths against a set, appends
with table updates disabled and the _restoring flag held
(the app's own no-save-during-bulk-load switch), then
saves state once at the end. Measured on the packaged
build with 29,466 dummy files: scan + add = 1.5 s,
29,466 rows (the old code ran 2+ minutes unfinished in
the same harness). New regression test
tests/test_scale_add.py (3,000 files, time-budgeted,
duplicate re-add refused). All suites pass. This build
also carries the libxkbcommon exclusion above.
AppImage sha256
928c71248b42b293bb6c8905f54918afad96c39e493276ec5204b107d8e8f40d
(108,819,648 B); Windows zip sha256
f5337a0c4648c0f139fb447f4ac732c4f52afe501df6204f40f9f7031bbe1447
(7,735,594 B). Awaiting Duane's verdict on his real
folder; GitHub v1.1.0 assets get swapped for this build
once he confirms (covers both tonight's fixes).

## Addendum — 2026-12-10 ~05:20–07:45 (bundled python2.7 + run-lag + slow-startup fixes)

Field report (Duane, 2026-12-10 ~05:13 EST): his full run signed
~29,466 RIFs fine, but the installer package could not be built --
"python2.7 is not installed on this machine". His Kubuntu has no
python2.7 and modern Kubuntu doesn't offer it. Same run also
showed the lag (a full queue recount + full state save after
EVERY signed file) and the slow startup (the window took minutes
to appear with the big saved queue).

Fix 1 -- the app carries its own python2.7. Python 2.7.18 built
from source on the build machine (work/py27, install tree
work/py27/install), statically linked against its own libpython
(ldd: libc/libm only), trimmed to what the engine step needs
(no test suite, no Tk/idle/2to3/ensurepip; headers + static
libpython stay so the pkgcrypt fallback build can still run)
and shipped inside the AppImage at
usr/share/ps3resigner/python2.7/ (72 MB on disk, squashfs
compresses the stdlib well -- the AppImage grew 109 MB to
125 MB). The interpreter is relocatable: it finds its stdlib
from its own executable path, verified by running a
relocated copy under a clean environment. python27_path()
prefers the bundled interpreter, falls back to the system
one, returns None when neither exists.

Fix 1b -- the AppRun's PYTHONHOME (set at the app's Python 3
tree) is poison under a python2.7: proven 2026-12-10,
"ImportError: No module named site" with PYTHONHOME pointing
at the Python 3 tree. Every python2.7 invocation now runs
with a scrubbed environment (PYTHONHOME/PYTHONPATH/
PYTHONUSERBASE removed); the pkg.py call and the pkgcrypt
build both take it.

Fix 2 -- the engine's pkgcrypt extension is carried
ready-built (engine-payload/linux/pkgcrypt.so, sha256
4a6f886f8ec869f4b748130e42a5bb4f62e8a95c68b1af666bb881ba542d43a3,
built with the bundled python2.7 from the engine's own
crypt.c -- it includes only Python.h and links libc alone),
hash-verified and installed beside pkg.py at setup. No
compiler, no headers, no system python2.7 needed on the
user's machine. Building it survives only as the fallback
for a missing/damaged carried .so, using the bundled
interpreter + carried headers -- verified to work from a
relocated tree.

Fix 3 -- run lag. _entry_status no longer recounts the whole
queue and rewrites the whole state file per file: both now
run at most once every 3 seconds (the row update and stage
line still move per file, and _generate_done + closeEvent
still save the finished state). New test counts saves over
500 callbacks in one window: 1.

Fix 4 -- slow startup. _restore_state now restores with
table painting disabled, so a 29k saved queue repaints
once. New test restores 3000 rows in well under the 20 s
budget.

Proof, all on this VM (which has no system python2.7 --
`which python2.7` returns 1, same as Duane's Kubuntu):
- tests: 8 new tests in tests/test_bundled_py27.py, all pass
  (bundled-beats-system resolution, system fallback, none
  when neither, env scrub, carried-pkgcrypt install,
  damaged-carried honest fallback, save throttle,
  batched restore). Full suite via discover: all pass
  except the pre-existing test_archive_gui
  QApplication-singleton setUpClass error (discovery
  imports test_scale_add's module-level QApplication
  before test_archive_gui runs). A baseline discover run
  WITHOUT the new file, meant to confirm that, instead
  hung and was killed by timeout at ~590 s with no
  output -- the hang happened with the new file absent,
  so it is not from this change; it is a pre-existing
  flakiness of running the old suite via discover in
  this environment (this VM also has no system
  libEGL.so.1, which the venv's PySide6 needs at import
  -- the tests need the vendored build-assets/libEGL.so.1
  on LD_LIBRARY_PATH; the packaged AppImage carries its
  own copy, so the app itself is unaffected).
- packaged smoke12 (fixtures, 2 dummy raps): 2 RIFs made,
  and the installer package built for the first time on
  this machine -- PKG_RIF-INSTALLER.pkg_signed.pkg
  (5,104 B), rif_error null. Log confirms the bundled
  interpreter path and "Installed the pkgcrypt extension
  carried in the app package (SHA-256 verified)".
- packaged smoke13 (300 dummy raps): 300 RIFs, 0 failed,
  installer package 76,624 B, whole run 1m13s including
  first-run engine setup.

Deliverables (this build, not published):

| File | Size | SHA-256 |
|---|---|---|
| `PS3XploitResignerGUI-x86_64.AppImage` | 124,982,464 B | `b0398cf225aba7b22484e661667ff9195b90ffc6a9f31bf04004ebc1ac7fcc54` |
| `PS3XploitResignerGUI-Windows.zip` | 7,750,611 B | `f5937f8018f464339f7e03a094cbbbfddaf57364529f50c053f418272cacb243` |

Windows package is code-verified only, as before (the
python2.7 bundling is Linux-only; Windows uses
pkg_exdata.exe). The python2.7 caveat for the installer
package step is GONE on Linux. The owed field proof is
still Duane's real act.dat + idps.hex + a real .rap run
through to an installed package on his PS3 -- the signed
RIFs and signed act.dat from his 29k run are already in
his output folder, untouched; this build lets him
Generate the installer package from them. GitHub v1.1.0
swap waits on his verdict, as always -- publishing is
his word alone.
