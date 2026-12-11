import queue
import time
from datetime import datetime, timedelta

import pymysql
from PySide6.QtCore import QThread, Signal

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS hosts (
        id INT AUTO_INCREMENT PRIMARY KEY,
        hostname VARCHAR(255) NOT NULL UNIQUE,
        os VARCHAR(255),
        cpu_model VARCHAR(255),
        cpu_cores INT,
        ram_total BIGINT,
        first_seen DATETIME NOT NULL,
        last_seen DATETIME NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS metrics (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        host_id INT NOT NULL,
        ts DATETIME NOT NULL,
        cpu FLOAT, ram FLOAT, swap FLOAT, disk FLOAT,
        net_up DOUBLE, net_down DOUBLE,
        disk_read DOUBLE, disk_write DOUBLE,
        processes INT,
        INDEX idx_metrics_host_ts (host_id, ts),
        FOREIGN KEY (host_id) REFERENCES hosts(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS process_samples (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        host_id INT NOT NULL,
        ts DATETIME NOT NULL,
        pid INT, name VARCHAR(255), cpu FLOAT, mem FLOAT,
        INDEX idx_proc_host_ts (host_id, ts),
        FOREIGN KEY (host_id) REFERENCES hosts(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS alerts (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        host_id INT NOT NULL,
        ts DATETIME NOT NULL,
        metric VARCHAR(32), level VARCHAR(16),
        value FLOAT, threshold FLOAT, message VARCHAR(255),
        INDEX idx_alert_host_ts (host_id, ts),
        FOREIGN KEY (host_id) REFERENCES hosts(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]


class Database:
    def __init__(self, cfg):
        self.cfg = dict(cfg)

    def connect(self, with_db=True):
        params = dict(
            host=self.cfg["host"],
            port=int(self.cfg["port"]),
            user=self.cfg["user"],
            password=self.cfg["password"],
            charset="utf8mb4",
            autocommit=True,
            connect_timeout=4,
            read_timeout=15,
            write_timeout=15,
            cursorclass=pymysql.cursors.DictCursor,
        )
        if with_db:
            params["database"] = self.cfg["database"]
        return pymysql.connect(**params)

    def ensure_schema(self):
        name = self.cfg["database"].replace("`", "")
        with self.connect(with_db=False) as conn, conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4")
        with self.connect() as conn, conn.cursor() as cur:
            for stmt in SCHEMA:
                cur.execute(stmt)

    def test(self):
        self.ensure_schema()
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT VERSION() AS v")
            return cur.fetchone()["v"]

    def _rows(self, sql, args=()):
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()

    def hosts(self):
        return self._rows("SELECT id, hostname, os, last_seen FROM hosts ORDER BY last_seen DESC")

    def metric_series(self, host_id, since, bucket):
        return self._rows(
            """SELECT FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(ts) / %s) * %s) AS t,
                      AVG(cpu) cpu, MAX(cpu) cpu_max, AVG(ram) ram, AVG(swap) swap, AVG(disk) disk,
                      AVG(net_up) net_up, AVG(net_down) net_down,
                      AVG(disk_read) disk_read, AVG(disk_write) disk_write, COUNT(*) n
               FROM metrics WHERE host_id = %s AND ts >= %s
               GROUP BY t ORDER BY t""",
            (bucket, bucket, host_id, since),
        )

    def metric_summary(self, host_id, since):
        rows = self._rows(
            """SELECT COUNT(*) n, AVG(cpu) cpu_avg, MAX(cpu) cpu_max, AVG(ram) ram_avg, MAX(ram) ram_max,
                      MAX(disk) disk_max, SUM(net_down) down_sum, SUM(net_up) up_sum
               FROM metrics WHERE host_id = %s AND ts >= %s""",
            (host_id, since),
        )
        return rows[0] if rows else {}

    def hourly_profile(self, host_id, since):
        return self._rows(
            """SELECT HOUR(ts) h, AVG(cpu) cpu, AVG(ram) ram
               FROM metrics WHERE host_id = %s AND ts >= %s GROUP BY h ORDER BY h""",
            (host_id, since),
        )

    def top_processes(self, host_id, since, limit=10):
        return self._rows(
            """SELECT name, AVG(cpu) cpu, AVG(mem) mem, COUNT(*) n
               FROM process_samples WHERE host_id = %s AND ts >= %s
               GROUP BY name ORDER BY cpu DESC LIMIT %s""",
            (host_id, since, limit),
        )

    def alerts(self, host_id, since, limit=500):
        return self._rows(
            """SELECT ts, metric, level, value, threshold, message FROM alerts
               WHERE host_id = %s AND ts >= %s ORDER BY ts DESC LIMIT %s""",
            (host_id, since, limit),
        )

    def alert_counts(self, host_id, since):
        return self._rows(
            """SELECT metric, level, COUNT(*) n FROM alerts
               WHERE host_id = %s AND ts >= %s GROUP BY metric, level""",
            (host_id, since),
        )

    def alert_times(self, host_id, since):
        return self._rows(
            "SELECT ts, level FROM alerts WHERE host_id = %s AND ts >= %s ORDER BY ts LIMIT 50000",
            (host_id, since),
        )

    def clear_alerts(self, host_id):
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM alerts WHERE host_id = %s", (host_id,))


class DbWriter(QThread):
    status_changed = Signal(bool, str)
    host_ready = Signal(int)

    def __init__(self, cfg, host_info, retention_days):
        super().__init__()
        self.cfg = dict(cfg)
        self.host_info = host_info
        self.retention_days = retention_days
        self.queue = queue.Queue(maxsize=5000)
        self.host_id = None
        self._running = True
        self._conn = None
        self._last_cleanup = 0
        self._last_try = 0

    def stop(self):
        self._running = False
        self.wait(3000)

    def push_metric(self, snap):
        self._put(("metric", snap))

    def push_alert(self, alert):
        self._put(("alert", alert))

    def _put(self, item):
        try:
            self.queue.put_nowait(item)
        except queue.Full:
            try:
                self.queue.get_nowait()
                self.queue.put_nowait(item)
            except queue.Empty:
                pass

    def _ensure(self):
        if self._conn is not None:
            try:
                self._conn.ping(reconnect=True)
                return True
            except pymysql.MySQLError:
                self._conn = None
        if time.time() - self._last_try < 5:
            return False
        self._last_try = time.time()
        try:
            db = Database(self.cfg)
            db.ensure_schema()
            self._conn = db.connect()
            self._register_host()
            self.status_changed.emit(True, f"MySQL {self.cfg['host']}:{self.cfg['port']}/{self.cfg['database']}")
            return True
        except Exception as exc:
            self._conn = None
            self.status_changed.emit(False, str(exc))
            return False

    def _register_host(self):
        info = self.host_info
        now = datetime.now()
        with self._conn.cursor() as cur:
            cur.execute(
                """INSERT INTO hosts (hostname, os, cpu_model, cpu_cores, ram_total, first_seen, last_seen)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE os = VALUES(os), cpu_model = VALUES(cpu_model),
                   cpu_cores = VALUES(cpu_cores), ram_total = VALUES(ram_total), last_seen = VALUES(last_seen)""",
                (info["hostname"], info["os"], info["cpu_model"][:255], info["cores"], info["ram_total"], now, now),
            )
            cur.execute("SELECT id FROM hosts WHERE hostname = %s", (info["hostname"],))
            self.host_id = cur.fetchone()["id"]
        self.host_ready.emit(self.host_id)

    def _write(self, kind, data):
        with self._conn.cursor() as cur:
            if kind == "metric":
                ts = datetime.fromtimestamp(data["ts"])
                cur.execute(
                    """INSERT INTO metrics (host_id, ts, cpu, ram, swap, disk, net_up, net_down,
                       disk_read, disk_write, processes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (self.host_id, ts, data["cpu"], data["ram"]["percent"], data["swap"]["percent"],
                     data["disk_main"], data["net_up"], data["net_down"],
                     data["disk_read"], data["disk_write"], data["proc_count"]),
                )
                procs = sorted(data.get("processes") or [], key=lambda p: p["cpu"], reverse=True)[:5]
                if procs:
                    cur.executemany(
                        "INSERT INTO process_samples (host_id, ts, pid, name, cpu, mem) VALUES (%s,%s,%s,%s,%s,%s)",
                        [(self.host_id, ts, p["pid"], p["name"][:255], p["cpu"], p["mem"]) for p in procs],
                    )
                cur.execute("UPDATE hosts SET last_seen = %s WHERE id = %s", (ts, self.host_id))
            else:
                cur.execute(
                    """INSERT INTO alerts (host_id, ts, metric, level, value, threshold, message)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (self.host_id, datetime.fromtimestamp(data["ts"]), data["metric"], data["level"],
                     data["value"], data["threshold"], data["message"][:255]),
                )

    def _cleanup(self):
        if time.time() - self._last_cleanup < 3600:
            return
        self._last_cleanup = time.time()
        cutoff = datetime.now() - timedelta(days=self.retention_days)
        with self._conn.cursor() as cur:
            for table in ("metrics", "process_samples", "alerts"):
                cur.execute(f"DELETE FROM {table} WHERE ts < %s LIMIT 50000", (cutoff,))

    def run(self):
        pending = None
        while self._running:
            if pending is None:
                try:
                    pending = self.queue.get(timeout=0.5)
                except queue.Empty:
                    continue
            if not self._ensure():
                time.sleep(0.5)
                continue
            try:
                self._write(*pending)
                pending = None
                self._cleanup()
            except pymysql.MySQLError as exc:
                self._conn = None
                self.status_changed.emit(False, str(exc))
        if self._conn is not None:
            self._conn.close()
