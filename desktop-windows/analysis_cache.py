"""Application-owned analysis cache. Documents and scripts live outside this directory."""

from io import BytesIO
from pathlib import Path
import pickle
import sqlite3
from uuid import uuid4

import app


UNKNOWN = "未识别"
SCHEMA = 2


class SnapshotReader(pickle.Unpickler):
    def find_class(self, module, name):
        if module == "app" and name == "Entity":
            return app.Entity
        raise pickle.UnpicklingError("Unexpected class in report")


class RawRows:
    def __init__(self, archive, category, size=0):
        self.archive = archive
        self.category = category
        self.size = size

    def append(self, raw):
        self.archive.pending.append((self.category, self.size, raw))
        self.size += 1
        if len(self.archive.pending) >= 2048:
            self.archive.flush()

    def __len__(self):
        return self.size

    def __iter__(self):
        return self.filtered("")

    def filtered(self, query):
        self.archive.flush()
        rows = self.archive.db.execute(
            "SELECT raw FROM events WHERE category = ? AND instr(raw, ?) > 0 ORDER BY seq",
            (self.category, query),
        )
        return (raw for (raw,) in rows)

    def selection(self, query):
        return RawSelection(self, query) if query else self


class RawSelection:
    def __init__(self, rows, query):
        self.rows = rows
        self.query = query
        self.size = rows.archive.page(rows.category, query, 0, 0)[0]

    def __len__(self):
        return self.size

    def __iter__(self):
        return self.rows.filtered(self.query)


class Archive(dict):
    def __init__(self, path, create=False):
        super().__init__()
        self.path = Path(path)
        self.pending = []
        self.db = sqlite3.connect(path, check_same_thread=False)
        if create:
            self.db.executescript("""
                CREATE TABLE events(category TEXT NOT NULL, seq INTEGER NOT NULL, raw TEXT NOT NULL,
                    PRIMARY KEY(category, seq)) WITHOUT ROWID;
                CREATE TABLE report(id INTEGER PRIMARY KEY, schema INTEGER, data BLOB);
            """)

    def setdefault(self, category, default=None):
        if category not in self:
            dict.__setitem__(self, category, RawRows(self, category))
        return self[category]

    def __setitem__(self, category, rows):
        self.flush()
        self.db.execute("DELETE FROM events WHERE category = ?", (category,))
        self.pop(category, None)
        target = self.setdefault(category)
        for row in rows:
            target.append(row)

    def flush(self):
        if self.pending:
            self.db.executemany("INSERT INTO events VALUES (?, ?, ?)", self.pending)
            self.pending.clear()

    def close(self, delete=False):
        self.db.close()
        if delete:
            self.path.unlink(missing_ok=True)

    def page(self, category, query, offset, limit):
        self.flush()
        if category not in self:
            return 0, []
        if not query:
            rows = self.db.execute(
                "SELECT raw FROM events WHERE category = ? AND seq >= ? ORDER BY seq LIMIT ?",
                (category, offset, limit),
            )
            return len(self[category]), [raw for (raw,) in rows]
        total = self.db.execute(
            "SELECT count(*) FROM events WHERE category = ? AND instr(raw, ?) > 0", (category, query)
        ).fetchone()[0]
        rows = self.db.execute(
            """SELECT raw FROM events WHERE category = ? AND instr(raw, ?) > 0
               ORDER BY seq LIMIT ? OFFSET ?""", (category, query, limit, offset),
        )
        return total, [raw for (raw,) in rows]

    def save(self, analysis, filename):
        state = {key: value for key, value in vars(analysis).items()
                 if key not in {"events", "rules", "ent_parser", "_ten", "_suz", "_ups"}}
        counts = {key: len(rows) for key, rows in self.items()}
        self.flush()
        self.db.execute("INSERT OR REPLACE INTO report VALUES (1, ?, ?)",
                        (SCHEMA, pickle.dumps((filename, state, counts), protocol=4)))
        self.db.commit()

    def restore(self):
        row = self.db.execute("SELECT schema, data FROM report WHERE id = 1").fetchone()
        if row is None or row[0] != SCHEMA:
            return None
        filename, state, counts = SnapshotReader(BytesIO(row[1])).load()
        analysis = app.Analysis()
        vars(analysis).update(state)
        analysis.use_lang(analysis.log_lang)
        analysis.events = self
        for category, size in counts.items():
            dict.__setitem__(self, category, RawRows(self, category, size))
        return analysis, filename


class Cache:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def new(self):
        analysis = app.Analysis()
        analysis.events = Archive(self.directory / ("report-" + uuid4().hex + ".sqlite3"), create=True)
        return analysis

    def _paths(self):
        return [path for path in self.directory.glob("report-*.sqlite3")
                if len(path.stem) == 39 and not path.is_symlink()]

    def restore(self):
        for path in sorted(self._paths(), key=lambda item: item.stat().st_mtime_ns, reverse=True):
            try:
                archive = Archive(path)
                try:
                    report = archive.restore()
                    if report:
                        return report
                except (sqlite3.Error, ValueError, AttributeError, EOFError, pickle.UnpicklingError):
                    pass
                archive.close()
            except (OSError, sqlite3.Error):
                continue
        return None

    def has_reports(self):
        for path in self._paths():
            try:
                db = sqlite3.connect(path)
                try:
                    if db.execute("SELECT 1 FROM report LIMIT 1").fetchone():
                        return True
                finally:
                    db.close()
            except sqlite3.Error:
                # An unreadable cache needs explicit confirmation as well.
                return True
        return False

    def cleanup(self, remove_reports):
        for path in self._paths():
            if not remove_reports:
                try:
                    db = sqlite3.connect(path)
                    try:
                        if db.execute("SELECT 1 FROM report LIMIT 1").fetchone():
                            continue
                    finally:
                        db.close()
                except sqlite3.Error:
                    continue
            path.unlink(missing_ok=True)
