#!/usr/bin/env python3
"""Offline invariants or explicit live checks of local VictoriaMetrics (no external hosts)."""
import argparse
import json
import pathlib
import re
import urllib.parse
import urllib.request
import simulator

ROOT = pathlib.Path(__file__).parent


def samples(text):
    result = {}
    for line in text.splitlines():
        if not line.startswith('#'):
            name, value = line.rsplit(' ', 1)
            result[name] = float(value)
    return result


def offline():
    import yaml
    compose = yaml.safe_load((ROOT/'compose.yaml').read_text())
    cfg = yaml.safe_load((ROOT/'scrape.yml').read_text())
    targets = json.loads((ROOT/'targets.json').read_text())
    dash = json.loads((ROOT/'dashboard.json').read_text())
    services = compose['services']
    assert set(services) == {'victoriametrics','vmagent','simulator','grafana'}
    assert all(port.startswith('127.0.0.1:') for service in services.values() for port in service.get('ports', []))
    assert all('/' not in t and t.split(':')[0] in services for group in targets for t in group['targets'])
    assert any(j['job_name']=='lab-targets' and 'file_sd_configs' in j for j in cfg['scrape_configs'])
    for scenario in ('normal','congested'):
        a, b = (samples(simulator.render(t,scenario)) for t in (10,20))
        assert len(a)==16 and a.keys()==b.keys()
        for k in a:
            if '_bytes_total' in k:
                assert b[k] > a[k]
            elif '_usage_percent' in k:
                assert 0<=b[k]<=100
        vlan = 'lab_vlan_rx_bytes_total{switch="switch-lab",vlan="102"}'
        observed=(b[vlan]-a[vlan])/10/1_000_000
        assert observed==(250 if scenario=='congested' else 42)
        assert b['lab_scenario_congested']==int(scenario=='congested')
    try:
        simulator.render(0,'invalid')
        raise AssertionError('invalid scenario accepted')
    except ValueError:
        pass
    expected=set(re.findall(r'^# TYPE (\w+)',simulator.render(0,'normal'),re.M))|{'up'}
    for panel in dash['panels']:
        for target in panel['targets']:
            metrics=set(re.findall(r'lab_\w+|\bup\b',target['expr']))-{'lab_targets'}
            assert metrics and metrics <=expected, (panel['title'],metrics)
            assert target['datasource']['uid']=='lab-vm'
    print('PASS: compose structure, local-only ports, file targets, counter rates, scenario checks, and dashboard metric references')


def live():
    query = urllib.parse.urlencode({'query':'up{job="lab-targets"}'})
    with urllib.request.urlopen('http://127.0.0.1:8428/api/v1/query?'+query, timeout=5) as r:
        j=json.load(r)
    assert j['status']=='success'
    rows=j['data']['result']
    assert rows and all(float(row['value'][1])==1 for row in rows), rows
    with urllib.request.urlopen('http://127.0.0.1:3000/api/health',timeout=5) as r:
        assert json.load(r)['database']=='ok'
    print('PASS: local VictoriaMetrics has a reachable synthetic target and Grafana database is healthy')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--live',action='store_true',help='check only a running local lab')
    args=parser.parse_args()
    offline()
    if args.live: live()
