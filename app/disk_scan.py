"""Read-only directory size scan, independent of the GUI."""

import heapq
import os
import stat
import time
from dataclasses import dataclass, field


class ScanCancelled(Exception):
    pass


@dataclass
class Folder:
    path: str
    size: int = 0
    files: int = 0
    direct_size: int = 0
    children: list = field(default_factory=list)


@dataclass
class ScanResult:
    root: Folder
    largest_files: list
    errors: int
    skipped_links: int
    elapsed: float
    folders: dict = field(default_factory=dict)


def scan_directory(path, cancel, progress=None):
    """Sum logical file sizes; retain folders and only the 50 largest files.

    Links and Windows reparse points are skipped to avoid loops and traversing
    junctions outside the selected directory. Hard links count per file name.
    """
    started = time.monotonic()
    path = os.path.abspath(os.path.expanduser(path))
    root = Folder(path)
    pending = [root]
    visited = []
    largest = []
    errors = skipped_links = files = 0
    last_update = started
    while pending:
        if cancel.is_set():
            raise ScanCancelled()
        folder = pending.pop()
        visited.append(folder)
        try:
            with os.scandir(folder.path) as entries:
                for entry in entries:
                    if cancel.is_set():
                        raise ScanCancelled()
                    try:
                        info = entry.stat(follow_symlinks=False)
                        reparse = getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
                        if stat.S_ISLNK(info.st_mode) or reparse:
                            skipped_links += 1
                            continue
                        if stat.S_ISDIR(info.st_mode):
                            child = Folder(entry.path)
                            folder.children.append(child)
                            pending.append(child)
                        elif stat.S_ISREG(info.st_mode):
                            folder.direct_size += info.st_size
                            folder.files += 1
                            files += 1
                            item = (info.st_size, entry.path)
                            if len(largest) < 50:
                                heapq.heappush(largest, item)
                            else:
                                heapq.heappushpop(largest, item)
                    except OSError:
                        errors += 1
                    now = time.monotonic()
                    if progress and now - last_update >= 0.15:
                        progress(files, len(visited), folder.path)
                        last_update = now
        except OSError:
            if folder is root:
                raise
            errors += 1

    for folder in reversed(visited):
        if cancel.is_set():
            raise ScanCancelled()
        folder.size = folder.direct_size + sum(child.size for child in folder.children)
        folder.files += sum(child.files for child in folder.children)
    return ScanResult(root, sorted(largest, reverse=True), errors, skipped_links,
                      time.monotonic() - started, {folder.path: folder for folder in visited})
