"""Inspect Codex writer locks and request termination of a verified local holder."""

import errno
import fcntl
import json
import os
import signal
import sqlite3
import stat
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from uuid import UUID


PROC = Path("/proc")
LOCK_DIR = "thread-writer-locks"


@dataclass(frozen=True)
class Writer:
    pid: int
    started: str
    executable: str


@dataclass(frozen=True)
class SessionLock:
    thread: str
    inode: tuple[int, int, int]
    pid: Optional[int]
    writer: Optional[Writer]


def process_stat(pid):
    fields = (PROC / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return int(fields[1]), fields[19]


def calling_processes():
    pids = set()
    pid = os.getpid()
    while pid and pid not in pids:
        pids.add(pid)
        pid, _ = process_stat(pid)
    return pids


def codex_writer(pid):
    proc = PROC / str(pid)
    try:
        if proc.stat().st_uid != os.getuid():
            return None
        _, started = process_stat(pid)
        executable = os.readlink(proc / "exe")
        if Path(executable.removesuffix(" (deleted)")).name in ("codex", "codex-cli"):
            return Writer(pid, started, executable)
    except OSError:
        pass
    return None


def kernel_writers():
    writers = {}
    for line in (PROC / "locks").read_text().splitlines():
        fields = line.split()
        if len(fields) < 6 or fields[1] != "FLOCK" or fields[3] != "WRITE":
            continue
        pid = int(fields[4])
        major, minor, inode = fields[5].split(":")
        writers[int(major, 16), int(minor, 16), int(inode)] = pid if pid > 0 else None
    return writers


def inode_key(info):
    return os.major(info.st_dev), os.minor(info.st_dev), info.st_ino


def has_writer(path, inode):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return False
    try:
        if inode_key(os.fstat(fd)) != inode:
            return False
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False
    finally:
        os.close(fd)


def session_locks(shared):
    held = kernel_writers()
    result = []
    processes = {}
    for path in (shared / LOCK_DIR).glob("*.lock"):
        try:
            if str(UUID(path.stem)) != path.stem:
                continue
            info = path.lstat()
        except (FileNotFoundError, ValueError):
            continue
        if not stat.S_ISREG(info.st_mode):
            continue
        inode = inode_key(info)
        if inode not in held and not has_writer(path, inode):
            continue
        pid = held.get(inode)
        if pid is not None and pid not in processes:
            processes[pid] = codex_writer(pid)
        result.append(SessionLock(path.stem, inode, pid, processes.get(pid)))
    return result


def session_labels(shared, database_dir, homes, threads):
    names, titles, indexed = {}, {}, {}
    saved = set()
    if not threads:
        return names
    database = database_dir / "state_5.sqlite"
    try:
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=0.15)) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(threads)")}
            name_column = "name" if "name" in columns else "NULL"
            preview_column = "preview" if "preview" in columns else "NULL"
            for thread in threads:
                row = db.execute(f"SELECT {name_column}, title, {preview_column} FROM threads WHERE id = ?",
                                 (thread,)).fetchone()
                if row:
                    saved.add(thread)
                    name, title, preview = row
                    if name and name.strip():
                        names[thread] = name.strip()
                    else:
                        title = next((text.strip() for text in (title, preview) if text and text.strip()), None)
                        if title:
                            titles[thread] = title
    except sqlite3.Error:
        pass

    remaining = threads - names.keys()
    if remaining:
        for home in homes:
            try:
                with (home / "session_index.jsonl").open(encoding="utf-8", errors="replace") as file:
                    for line in file:
                        try:
                            entry = json.loads(line)
                        except ValueError:
                            continue
                        if not isinstance(entry, dict):
                            continue
                        thread, name = entry.get("id"), entry.get("thread_name")
                        if isinstance(thread, str) and thread in remaining and isinstance(name, str) and name.strip():
                            updated = str(entry.get("updated_at", ""))
                            if updated >= indexed.get(thread, ("", ""))[0]:
                                indexed[thread] = updated, name.strip()
            except OSError:
                continue
    missing = threads - saved - indexed.keys()
    if missing:
        for folder in ("sessions", "archived_sessions"):
            for path in (shared / folder).rglob("rollout-*.jsonl*"):
                filename = path.name.removesuffix(".zst")
                if not filename.endswith(".jsonl"):
                    continue
                thread = filename.removesuffix(".jsonl")[-36:]
                if thread in missing and path.is_file():
                    saved.add(thread)
                    missing.remove(thread)
                    if not missing:
                        break
            if not missing:
                break
    return {**{thread: f"Session {thread[:8]}" for thread in saved}, **titles,
            **{thread: entry[1] for thread, entry in indexed.items()}, **names}


def request_release(shared, writer, confirmed):
    if not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal"):
        raise ValueError("This system cannot safely stop the owner. Close Codex in its original terminal.")
    if writer.pid in calling_processes():
        raise ValueError("This Codex process launched mcdx. Exit Codex in its original terminal instead.")
    try:
        fd = os.pidfd_open(writer.pid)
    except ProcessLookupError as exc:
        raise ValueError("The owning process has exited. Refresh the lock list.") from exc
    except OSError as exc:
        if exc.errno in (errno.ENOSYS, errno.EINVAL):
            raise ValueError("This Linux kernel does not support safe process signaling.") from exc
        raise
    try:
        current = {lock for lock in session_locks(shared) if lock.pid == writer.pid}
        if current != confirmed or any(lock.writer != writer for lock in current):
            raise ValueError("The owner or its locks changed. Review the current list and confirm again.")
        signal.pidfd_send_signal(fd, signal.SIGTERM)
    finally:
        os.close(fd)
