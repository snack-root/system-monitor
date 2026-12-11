import time

from .theme import level_for

METRIC_NAMES = {"cpu": "CPU", "ram": "RAM", "disk": "Ổ đĩa", "swap": "Swap"}
LEVEL_NAMES = {"warning": "Cảnh báo", "critical": "Nguy hiểm"}
RANK = {"ok": 0, "warning": 1, "critical": 2}


class AlertEngine:
    def __init__(self, cfg):
        self.configure(cfg)
        self.streak = {k: 0 for k in METRIC_NAMES}
        self.last = {k: (0.0, "ok") for k in METRIC_NAMES}

    def configure(self, cfg):
        self.thresholds = cfg["thresholds"]
        self.sustain = max(int(cfg["alert_sustain"]), 1)
        self.cooldown = int(cfg["alert_cooldown_s"])

    @staticmethod
    def values(snap):
        return {"cpu": snap["cpu"], "ram": snap["ram"]["percent"], "disk": snap["disk_main"], "swap": snap["swap"]["percent"]}

    def check(self, snap):
        out = []
        now = time.time()
        for metric, value in self.values(snap).items():
            level = level_for(value, self.thresholds[metric])
            if level == "ok":
                self.streak[metric] = 0
                if now - self.last[metric][0] > self.cooldown:
                    self.last[metric] = (self.last[metric][0], "ok")
                continue
            self.streak[metric] += 1
            if self.streak[metric] < self.sustain:
                continue
            last_ts, last_level = self.last[metric]
            if RANK[level] > RANK[last_level] or now - last_ts >= self.cooldown:
                threshold = self.thresholds[metric][1 if level == "critical" else 0]
                self.last[metric] = (now, level)
                out.append({
                    "ts": snap["ts"], "metric": metric, "level": level, "value": round(value, 1),
                    "threshold": threshold,
                    "message": f"{METRIC_NAMES[metric]} đạt {value:.1f}% (ngưỡng {LEVEL_NAMES[level].lower()} {threshold}%)",
                })
        return out
