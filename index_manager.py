# index_manager.py
import os
import sqlite3
import threading
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class IndexManager:
    def __init__(self, search_paths, db_path=None):
        self.search_paths = [str(Path(p).expanduser()) for p in search_paths]
        self.db_path = db_path or str(Path.home() / ".mac_search_index.db")
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._init_db()
        self.lock = threading.Lock()
        self._observer = None

    def _init_db(self):
        c = self.conn.cursor()
        c.execute("""
        CREATE TABLE IF NOT EXISTS files (
            path TEXT PRIMARY KEY,
            name TEXT,
            mtime REAL
        )""")
        c.execute("CREATE INDEX IF NOT EXISTS idx_name ON files(name)")
        self.conn.commit()

    def rebuild_index(self):
        self.clear_index()
        for base_path in self.search_paths:
            if os.path.exists(base_path):
                self._scan_path(base_path)

    def _scan_path(self, path):
        for root, dirs, files in os.walk(path):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in files:
                fp = os.path.join(root, f)
                self._update_file(fp)

    def _update_file(self, file_path):
        if not os.path.exists(file_path):
            return
        try:
            mtime = os.path.getmtime(file_path)
            name = os.path.basename(file_path)
            with self.lock:
                self.conn.execute(
                    "INSERT OR REPLACE INTO files(path, name, mtime) VALUES (?, ?, ?)",
                    (file_path, name, mtime)
                )
                self.conn.commit()
        except Exception:
            pass

    def remove_file(self, file_path):
        with self.lock:
            self.conn.execute("DELETE FROM files WHERE path=?", (file_path,))
            self.conn.commit()

    def search_name(self, query, max_results=5000):
        like_query = f"%{query}%"
        with self.lock:
            c = self.conn.cursor()
            c.execute("SELECT path, name FROM files WHERE name LIKE ? LIMIT ?", (like_query, max_results))
            return [{"path": row[0], "name": row[1]} for row in c.fetchall()]

    def clear_index(self):
        with self.lock:
            self.conn.execute("DELETE FROM files")
            self.conn.commit()

    def start_monitoring(self):
        event_handler = _FSHandler(self)
        self._observer = Observer()
        for path in self.search_paths:
            if os.path.exists(path):
                self._observer.schedule(event_handler, path, recursive=True)
        self._observer.start()

    def stop_monitoring(self):
        if self._observer:
            self._observer.stop()
            self._observer.join()

class _FSHandler(FileSystemEventHandler):
    def __init__(self, index_manager: IndexManager):
        super().__init__()
        self.index_manager = index_manager

    def on_created(self, event):
        if not event.is_directory:
            self.index_manager._update_file(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self.index_manager._update_file(event.src_path)

    def on_deleted(self, event):
        if not event.is_directory:
            self.index_manager.remove_file(event.src_path)
