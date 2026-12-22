"""VM Placement + Energy Monitoring modules.

Compares the existing approach (First Fit, every server stays powered on)
with EnerCloud (power-aware best-fit-decreasing + consolidation + sleep state)
over a 24-hour workload.
"""
import math
import random
from dataclasses import dataclass

import pandas as pd

SERVER_TYPES = [
    {"cpu": 8, "ram": 32, "p_idle": 70.0, "p_max": 180.0},
    {"cpu": 16, "ram": 64, "p_idle": 100.0, "p_max": 250.0},
    {"cpu": 32, "ram": 128, "p_idle": 160.0, "p_max": 400.0},
]
P_SLEEP = 10.0  # watts drawn by a server in sleep state


@dataclass
class Server:
    sid: int
    cpu: int
    ram: int
    p_idle: float
    p_max: float
    used_cpu: float = 0.0
    used_ram: float = 0.0
    on: bool = False

    def fits(self, vm) -> bool:
        return self.used_cpu + vm["cpu"] <= self.cpu and self.used_ram + vm["ram"] <= self.ram

    def assign(self, vm) -> None:
        self.used_cpu += vm["cpu"]
        self.used_ram += vm["ram"]
        self.on = True

    def power(self) -> float:
        if not self.on:
            return P_SLEEP
        return self.p_idle + (self.p_max - self.p_idle) * self.used_cpu / self.cpu

    def extra_power(self, vm) -> float:
        """Estimated extra watts if this VM is placed here (includes wake-up cost)."""
        dynamic = (self.p_max - self.p_idle) * vm["cpu"] / self.cpu
        wake = 0.0 if self.on else self.p_idle - P_SLEEP
        return dynamic + wake


def build_servers(n: int):
    return [Server(i, **SERVER_TYPES[i % len(SERVER_TYPES)]) for i in range(n)]


def make_vms(count: int, rng: random.Random):
    vms = []
    for i in range(count):
        cpu = rng.choice([1, 2, 2, 4, 4, 8])
        vms.append({"id": i, "cpu": cpu, "ram": cpu * rng.choice([2, 4])})
    return vms


def place_existing(servers, vms) -> int:
    """First Fit: all servers stay on, no energy awareness."""
    rejected = 0
    for s in servers:
        s.on = True
    for vm in vms:
        for s in servers:
            if s.fits(vm):
                s.assign(vm)
                break
        else:
            rejected += 1
    return rejected


def place_enercloud(servers, vms) -> int:
    """Power-aware best-fit-decreasing: pick the host with the lowest extra power.
    Servers that receive no VM stay in sleep state."""
    rejected = 0
    for vm in sorted(vms, key=lambda v: v["cpu"], reverse=True):
        candidates = [s for s in servers if s.fits(vm)]
        if not candidates:
            rejected += 1
            continue
        min(candidates, key=lambda s: s.extra_power(vm)).assign(vm)
    return rejected


def _stats(servers):
    active = [s for s in servers if s.on]
    power = sum(s.power() for s in servers)
    cap = sum(s.cpu for s in active)
    util = 100 * sum(s.used_cpu for s in active) / cap if cap else 0.0
    return power, len(active), util


def demand_factor(hour: int) -> float:
    """Daily workload curve: low at night, peak mid-afternoon."""
    return 0.6 + 0.4 * math.sin((hour - 8) / 24 * 2 * math.pi)


def run_simulation(n_servers: int = 20, peak_vms: int = 60, seed: int = 42) -> pd.DataFrame:
    rng = random.Random(seed)
    rows = []
    for hour in range(24):
        vms = make_vms(max(1, round(peak_vms * demand_factor(hour))), rng)
        old, new = build_servers(n_servers), build_servers(n_servers)
        rej_old = place_existing(old, vms)
        rej_new = place_enercloud(new, vms)
        p_old, a_old, u_old = _stats(old)
        p_new, a_new, u_new = _stats(new)
        rows.append({
            "Hour": hour,
            "VMs": len(vms),
            "Existing power (W)": round(p_old, 1),
            "EnerCloud power (W)": round(p_new, 1),
            "Existing active servers": a_old,
            "EnerCloud active servers": a_new,
            "Existing utilization (%)": round(u_old, 1),
            "EnerCloud utilization (%)": round(u_new, 1),
            "Existing rejected VMs": rej_old,
            "EnerCloud rejected VMs": rej_new,
        })
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame) -> dict:
    e_old = df["Existing power (W)"].sum() / 1000  # 1-hour steps -> kWh
    e_new = df["EnerCloud power (W)"].sum() / 1000
    return {
        "energy_old": e_old,
        "energy_new": e_new,
        "saving_pct": 100 * (e_old - e_new) / e_old if e_old else 0.0,
        "active_old": df["Existing active servers"].mean(),
        "active_new": df["EnerCloud active servers"].mean(),
        "util_old": df["Existing utilization (%)"].mean(),
        "util_new": df["EnerCloud utilization (%)"].mean(),
        "rejected_old": int(df["Existing rejected VMs"].sum()),
        "rejected_new": int(df["EnerCloud rejected VMs"].sum()),
    }
