#!/usr/bin/env python3
"""Deterministic, synthetic lab metrics. No real network devices are contacted."""
import math
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

START = time.monotonic()
VLAN_BASE_MBPS = {"101": 25.0, "102": 42.0, "103": 12.0}


def render(elapsed: float, scenario: str) -> str:
    if scenario not in ("normal", "congested"):
        raise ValueError("LAB_SCENARIO must be normal or congested")
    t = max(0, elapsed)
    lines = [
        "# HELP lab_vlan_rx_bytes_total Synthetic cumulative VLAN received bytes.",
        "# TYPE lab_vlan_rx_bytes_total counter",
    ]
    rates = dict(VLAN_BASE_MBPS)
    if scenario == "congested":
        rates["102"] = 250.0
    for vlan, mbps in rates.items():
        lines.append(f'lab_vlan_rx_bytes_total{{switch="switch-lab",vlan="{vlan}"}} {int(t * mbps * 1_000_000)}')
    lines += ["# HELP lab_vlan_tx_bytes_total Synthetic cumulative VLAN transmitted bytes.", "# TYPE lab_vlan_tx_bytes_total counter"]
    for vlan, mbps in rates.items():
        lines.append(f'lab_vlan_tx_bytes_total{{switch="switch-lab",vlan="{vlan}"}} {int(t * mbps * 0.6 * 1_000_000)}')
    for metric, base in (("cpu", 35), ("memory", 48), ("disk", 57)):
        name = f"lab_node_{metric}_usage_percent"
        lines += [f"# HELP {name} Synthetic node {metric} utilization in percent.", f"# TYPE {name} gauge"]
        for i, node in enumerate(("node-a", "node-b", "node-c")):
            value = base + 7 * i + 6 * math.sin(t / 30 + i)
            if scenario == "congested" and node == "node-b" and metric == "cpu":
                value = 91 + 2 * math.sin(t / 30)
            lines.append(f'{name}{{node="{node}"}} {value:.3f}')
    lines += ["# HELP lab_scenario_congested Whether the synthetic congestion scenario is active.", "# TYPE lab_scenario_congested gauge", f"lab_scenario_congested {int(scenario == 'congested')}"]
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/metrics":
            body = render(time.monotonic() - START, self.server.scenario).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok\n")
        else:
            self.send_error(404)


if __name__ == "__main__":
    scenario = os.environ.get("LAB_SCENARIO", "normal")
    render(0, scenario)  # fail closed on invalid config
    with ThreadingHTTPServer(("0.0.0.0", 9100), Handler) as server:
        server.scenario = scenario
        server.serve_forever()
