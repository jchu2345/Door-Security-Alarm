#!/usr/bin/env python3
"""Export every external node and component current for the build reference.
CD4093BE baseline; 8 mA at 9 V represented by a 1125-ohm active-buzzer load.
No changes to the released schematic or its verification results.
"""
from pathlib import Path
import sys,json,hashlib,shutil
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import simulate_design as sim
OUT=ROOT/'simulation/bench_reference';OUT.mkdir(exist_ok=True)
sim.RES=OUT
case=dict(name='bench_sequence_8mA',stop=15,supply=9,buzzer_current=.008,trim_ohms=80000,
 door=[(0,1),(5,0),(7,1),(9,0)],button=[(0,0),(.1,1),(.3,0),(8,1),(10,0)],
 samples=[(4.5,0,'Armed with closed door'),(5.3,1,'Ordinary door opening alarms'),(7.5,1,'Closed door retains alarm'),(8.5,0,'Held RESET clears'),(9.5,0,'Held RESET permits open door'),(12.9,0,'Open door during release grace'),(13.5,1,'Open door after grace alarms')],
 quiet_grace_windows=[(.2,3.25),(8.1,12.95)],measure_delays=[{'release':10,'alarm_expected':True}],ordinary_openings=[5],oscillation_windows=[(5.2,7.8)])
base_deck=sim.deck
node_names=sorted(set(sim.netmap.values())-{'0'})
node_expr=[f'v({n})' for n in node_names]
saved=[]
for ref in sim.comp:
 if ref.startswith('D'):saved.append(f'@{ref.lower()}[id]')
 if ref.startswith('Q'):saved += [f'@{ref.lower()}[{p}]' for p in ['ib','ic','ie']]
 if ref.startswith('C'):saved.append(f'@{ref.lower()}[i]')
expressions=node_expr+saved+['i(VSUP)']
def deck(c):
 s=base_deck(c).replace('.control','.save all '+' '.join(saved)+'\n.control')
 s=s.replace('quit\n.endc','wrdata bench_all.dat '+' '.join(expressions)+'\nquit\n.endc')
 return s
sim.deck=deck
(OUT/'expressions.json').write_text(json.dumps(expressions,indent=2))
r,_=sim.run(case,'/private/tmp/door-alarm-tools/ngspice-install/bin/ngspice')
print(json.dumps({'passed':r['passed'],'checks':len(r['checks']),'failed':[c for c in r['checks'] if not c['passed']]},indent=2),flush=True)
assert r['passed']
a=np.loadtxt(OUT/'bench_all.dat',skiprows=1)
assert a.shape[1]==len(expressions)+1 and a[-1,0]>=15-1e-6
(OUT/'measurement_metadata.json').write_text(json.dumps({'case':case,'expressions':expressions,'electrical_sha256':sim.electrical_digest,'models_sha256':sim.model_digest,'deck_sha256':hashlib.sha256((OUT/(case['name']+'.cir')).read_bytes()).hexdigest(),'samples':len(a),'complete':True,'buzzer_model':'1125 ohm equivalent; rated 8mA at 9V, not a detailed OBO-35C1 model'},indent=2))
print('Saved all external node voltages and component currents.',flush=True)
