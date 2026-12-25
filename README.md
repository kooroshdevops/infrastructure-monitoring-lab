# Infrastructure Monitoring Lab

**Reproducible, Prometheus-compatible observability for a competition infrastructure scenario.**

A sanitized portfolio reconstruction of engineering work on competition infrastructure: collecting telemetry, monitoring Linux systems and network VLAN traffic, and presenting operational health through Grafana. This repository deliberately contains no actual competition inventory, network addresses, credentials, dashboards, logs, or internal configurations. The simulated data and names are independent fixtures, not a deployment export.

## Architecture

```text
Synthetic nodes + switch/VLAN metrics
              | /metrics
              v
        vmagent (file discovery)  <-- local component /metrics
              | Prometheus remote write
              v
        VictoriaMetrics (time-series storage)
              | Prometheus-compatible query API
              v
           Grafana (provisioned dashboards)
```

This lab uses VictoriaMetrics and vmagent rather than a Prometheus server, preserving the Prometheus exposition and query model while reflecting the original monitoring architecture. Production network devices normally require authenticated exporters (such as SNMP exporter for switches and node exporter on hosts); those integrations are represented with synthetic fixtures here so this lab never queries a real switch or device.

### Highlights

- Containerized scrape, remote-write ingestion, storage, and visualization.
- File-based target discovery independent of server code; no scanning or external inventory.
- Per-VLAN RX/TX rates, per-node CPU/memory/disk utilization, and real scrape health (`up`).
- Controlled congestion scenario: one synthetic VLAN rises above its illustrative threshold, with elevated CPU on one synthetic node. No firewall or live network changes are made.
- Provisioned read-only Grafana dashboard and bounded retention; UI and query endpoints bind to loopback only.

## Reproduce

Requirements: Linux/macOS, Docker Engine and Docker Compose v2; network access to the pinned images on first use. These are pinned image versions from the prior project, not a claim that they are the latest releases.

```sh
docker compose config -q
docker compose up -d
# allow at least 60 seconds for the rate() window to fill
python3 -m pip install PyYAML
python3 verify.py --live
```

Open <http://127.0.0.1:3000> and select **Infrastructure Lab → Infrastructure Monitoring Lab | Synthetic**. Anonymous viewing is intentionally enabled for this **local-only demo**. Do not expose these ports, this Grafana configuration, or the simulation service to an untrusted network. A production deployment requires authenticated access, its own retention policy and secure management of secrets.

## Operational exercise: investigate a VLAN traffic spike

1. In the normal scenario, VLAN 102 has an expected receive rate around **42 MB/s** (decimal bytes/second, not megabits/sec).
2. Switch the synthetic simulator to congestion, keeping the monitoring pipeline running:

   ```sh
   LAB_SCENARIO=congested docker compose up -d --force-recreate simulator
   ```

3. Wait at least a minute for the fresh rate window. VLAN 102 should approach **250 MB/s** and node-b CPU should approach 91%. Red threshold lines mark 200 MB/s and 80% CPU; these are illustrative thresholds, not measurement of a real network or a configured notification.
4. Check `up` before assuming a missing metric means low usage. Explain how a failed exporter, unavailable network path, or counter reset can affect the graph. The restart resets the cumulative counters; PromQL `rate` handles resets but data may be transient during startup.
5. Restore the baseline:

   ```sh
   LAB_SCENARIO=normal docker compose up -d --force-recreate simulator
   ```

Example PromQL (VictoriaMetrics-compatible):

```promql
sum by (vlan) (rate(lab_vlan_rx_bytes_total[1m])) / 1000000
```

```promql
up{job="lab-targets"}
```

These demonstrate throughput and scrape availability separately. The lab does not automatically block traffic or send an alert. The threshold is displayed in a dashboard rather than enforced by an automated mitigation.

## Files

| File | Role |
| --- | --- |
| `compose.yaml` | Four isolated services: vmagent, VictoriaMetrics, simulator and Grafana |
| `scrape.yml`, `targets.json` | Scrape scheduling and file-based service discovery |
| `simulator.py` | Deterministic Prometheus-text metrics; normal and congested scenarios |
| `datasource.yml`, `dashboard-provider.yml`, `dashboard.json` | Grafana provisioning and dashboard |
| `verify.py` | Offline checks, plus opt-in live health checks |

## Verification and limits

- `python3 verify.py`: checks Compose structure, loopback-only ports, file-discovery targets, metric counters, simulated rates and gauges, and dashboard metric references.
- The synthetic HTTP exporter was also exercised locally on a loopback test server for `/metrics` and `/health`.
- Docker Engine was not available in the preparation environment. A full multi-container run and the live Grafana rendering were **not** verified there; use the commands above on a Docker host. The values in this lab are synthetic examples, not measured production throughput or service availability.
- The original deployment involved physical network equipment and monitoring of Linux hosts; the lab intentionally excludes physical SNMP authentication, real topology, bandwidth baselines, production dashboards and credentials.

Stop the lab without deleting the local data: `docker compose down`. If you want to delete **only this disposable lab's data volumes**, run `docker compose down -v`; this cannot be undone. Never run volume removal against a shared or production Compose project.
