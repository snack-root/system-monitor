"""Isolate slow Windows process queries from the GUI's Python interpreter."""

import multiprocessing
from queue import Empty, Full
import time

import psutil


def sample_processes(cores, stop=None):
    result = []
    attrs = ["pid", "name", "username", "status", "num_threads", "memory_info", "memory_percent", "create_time"]
    for proc in psutil.process_iter(attrs):
        if stop is not None and stop.is_set():
            return None
        try:
            info = proc.info
            if info["pid"] == 0:
                continue
            result.append({
                "pid": info["pid"],
                "name": info["name"] or "?",
                "user": (info["username"] or "").split("\\")[-1],
                "status": info["status"],
                "threads": info["num_threads"] or 0,
                "cpu": round(proc.cpu_percent(None) / cores, 1),
                "mem": round(info["memory_percent"] or 0, 2),
                "rss": info["memory_info"].rss if info["memory_info"] else 0,
                "started": info["create_time"] or 0,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return result


def _run_sampler(output, stop, cores):
    # A bounded queue keeps only the newest snapshot and cannot hold up exit.
    output.cancel_join_thread()
    while not stop.is_set():
        started = time.monotonic()
        try:
            rows = sample_processes(cores, stop)
        except (psutil.Error, OSError):
            rows = None
        if rows is not None and not stop.is_set():
            try:
                output.put_nowait(rows)
            except Full:
                try:
                    output.get_nowait()
                    output.put_nowait(rows)
                except (Empty, Full):
                    pass
        stop.wait(max(1.0, 3.0 - (time.monotonic() - started)))


class ProcessSampler:
    def __init__(self, cores):
        self.cores = cores
        self.process = None
        self.output = None
        self.stop_event = None

    def start(self):
        if self.process is not None:
            return
        context = multiprocessing.get_context("spawn")
        self.output = context.Queue(maxsize=1)
        self.stop_event = context.Event()
        self.process = context.Process(target=_run_sampler,
                                       args=(self.output, self.stop_event, self.cores),
                                       name="SystemMonitorProcessSampler", daemon=True)
        self.process.start()

    def poll(self):
        latest = None
        if self.output is not None:
            try:
                while True:
                    latest = self.output.get_nowait()
            except Empty:
                pass
        return latest

    def stop(self):
        if self.process is None:
            return
        self.stop_event.set()
        self.process.join(timeout=0.5)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(timeout=1.0)
        if not self.process.is_alive():
            self.process.close()
        self.output.cancel_join_thread()
        self.output.close()
        self.process = self.output = self.stop_event = None
