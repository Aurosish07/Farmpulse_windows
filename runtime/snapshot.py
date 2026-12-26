"""Snapshot before migration, while the application has exclusive use of the profile."""
from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED


def backup(home: Path):
    db = home / "farm.sqlite3"
    folder = home / "backups"
    dest = folder / f"farm-{date.today()}.zip"
    if not db.exists() or dest.exists():
        return
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as work:
        copy = Path(work) / db.name
        with closing(sqlite3.connect(db)) as source, closing(sqlite3.connect(copy)) as target:
            source.backup(target)
            if target.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise RuntimeError("Database health check failed")
        archive = Path(work) / "snapshot.zip"
        with ZipFile(archive, "w", ZIP_DEFLATED) as out:
            out.write(copy, db.name)
            for item in (home / "media").rglob("*"):
                if item.is_file() and not item.is_symlink():
                    out.write(item, item.relative_to(home))
        with ZipFile(archive) as check:
            if check.testzip():
                raise RuntimeError("Backup verification failed")
        archive.replace(dest)
    for old in sorted(folder.glob("farm-????-??-??.zip"))[:-7]:
        old.unlink()
