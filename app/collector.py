import os
import platform
import socket
import time

import psutil
from PySide6.QtCore import QObject, QTimer, Signal, Slot


def cpu_model():
    if platform.system() == "Windows":
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    if os.path.exists("/proc/cpuinfo"):
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    return platform.processor() or "Unknown CPU"


def host_info():
    return {
        "hostname": socket.gethostname(),
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "cpu_model": cpu_model(),
        "cores": psutil.cpu_count(logical=True) or 1,
        "physical_cores": psutil.cpu_count(logical=False) or 1,
        "ram_total": psutil.virtual_memory().total,
        "boot_time": psutil.boot_time(),
        "python": platform.python_version(),
    }


def main_mount():
    if platform.system() == "Windows":
        return os.environ.get("SystemDrive", "C:") + "\\"
    return "/"


class Collector(QObject):
    sampled = Signal(dict)

    def __init__(self, interval_ms=1000):
        super().__init__()
        self.interval_ms = interval_ms
        self.timer = None
        self.cores = psutil.cpu_count(logical=True) or 1
        self.mount = main_mount()
        self._prev = None
        self._tick = 0
        self._processes = []
        self._partitions = []
        self._net_if = {}

    @Slot()
    def start(self):
        psutil.cpu_percent(percpu=True)
        self._prev = self._counters()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.sample)
        self.timer.start(self.interval_ms)

    @Slot(int)
    def set_interval(self, ms):
        self.interval_ms = ms
        if self.timer:
            self.timer.setInterval(ms)

    @Slot()
    def stop(self):
        if self.timer:
            self.timer.stop()

    def _counters(self):
        net = psutil.net_io_counters()
        disk = psutil.disk_io_counters()
        cpu = psutil.cpu_stats()
        return {
            "t": time.monotonic(),
            "sent": net.bytes_sent, "recv": net.bytes_recv,
            "read": disk.read_bytes if disk else 0, "write": disk.write_bytes if disk else 0,
            "ctx": cpu.ctx_switches, "irq": cpu.interrupts,
        }

    def _scan_processes(self):
        result = []
        attrs = ["pid", "name", "username", "status", "num_threads", "memory_info", "memory_percent", "create_time"]
        for proc in psutil.process_iter(attrs):
            try:
                info = proc.info
                if info["pid"] == 0:
                    continue
                cpu = proc.cpu_percent(None) / self.cores
                mem = info["memory_info"].rss if info["memory_info"] else 0
                result.append({
                    "pid": info["pid"],
                    "name": info["name"] or "?",
                    "user": (info["username"] or "").split("\\")[-1],
                    "status": info["status"],
                    "threads": info["num_threads"] or 0,
                    "cpu": round(cpu, 1),
                    "mem": round(info["memory_percent"] or 0, 2),
                    "rss": mem,
                    "started": info["create_time"] or 0,
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return result

    def _scan_partitions(self):
        parts = []
        for p in psutil.disk_partitions(all=False):
            if "cdrom" in p.opts or not p.fstype:
                continue
            try:
                u = psutil.disk_usage(p.mountpoint)
            except (PermissionError, OSError):
                continue
            parts.append({
                "device": p.device, "mount": p.mountpoint, "fstype": p.fstype,
                "total": u.total, "used": u.used, "free": u.free, "percent": u.percent,
            })
        return parts

    def _scan_interfaces(self):
        stats = psutil.net_if_stats()
        out = {}
        for name, c in psutil.net_io_counters(pernic=True).items():
            st = stats.get(name)
            if st and st.isup and (c.bytes_sent or c.bytes_recv):
                out[name] = {"sent": c.bytes_sent, "recv": c.bytes_recv, "speed": st.speed}
        return out

    @Slot()
    def sample(self):
        now, prev = self._counters(), self._prev
        dt = max(now["t"] - prev["t"], 1e-3)
        rate = lambda k: max(now[k] - prev[k], 0) / dt
        self._prev = now

        if self._tick % 3 == 0:
            self._processes = self._scan_processes()
        if self._tick % 10 == 0:
            self._partitions = self._scan_partitions()
            self._net_if = self._scan_interfaces()
        self._tick += 1

        per_cpu = psutil.cpu_percent(percpu=True)
        vm = psutil.virtual_memory()
        sw = psutil.swap_memory()
        freq = psutil.cpu_freq()
        main = next((p for p in self._partitions if p["mount"].lower() == self.mount.lower()), None)
        if main is None and self._partitions:
            main = self._partitions[0]
        battery = None
        try:
            b = psutil.sensors_battery()
            if b:
                battery = {"percent": b.percent, "plugged": b.power_plugged}
        except (AttributeError, NotImplementedError):
            pass

        self.sampled.emit({
            "ts": time.time(),
            "cpu": round(sum(per_cpu) / len(per_cpu), 1) if per_cpu else 0.0,
            "per_cpu": per_cpu,
            "freq": freq.current if freq else 0,
            "freq_max": freq.max if freq else 0,
            "ctx_rate": rate("ctx"),
            "irq_rate": rate("irq"),
            "ram": {"total": vm.total, "used": vm.total - vm.available, "available": vm.available, "percent": vm.percent},
            "swap": {"total": sw.total, "used": sw.used, "percent": sw.percent},
            "partitions": self._partitions,
            "disk_main": main["percent"] if main else 0.0,
            "disk_main_mount": main["mount"] if main else self.mount,
            "disk_read": rate("read"),
            "disk_write": rate("write"),
            "disk_read_total": now["read"],
            "disk_write_total": now["write"],
            "net_up": rate("sent"),
            "net_down": rate("recv"),
            "net_sent_total": now["sent"],
            "net_recv_total": now["recv"],
            "interfaces": self._net_if,
            "processes": self._processes,
            "proc_count": len(self._processes),
            "threads": sum(p["threads"] for p in self._processes),
            "uptime": time.time() - psutil.boot_time(),
            "battery": battery,
        })
