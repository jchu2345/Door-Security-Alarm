#!/usr/bin/env python3
"""Independent slow-ramp sanity check of the patched threshold tables."""
from pathlib import Path
import subprocess,os,json,shutil,hashlib
import numpy as np
HERE=Path(__file__).resolve().parent
OUT=HERE/'threshold_checks';OUT.mkdir(exist_ok=True)
(OUT/'.spiceinit').write_text((HERE/'.spiceinit').read_text())
checks=[]
for supply,positive,negative in [(8.5,4.55,3.84),(9,4.8,4.06),(9.5,5.05,4.28)]:
 name=f'threshold_{supply}V'
 deck=f'''Threshold sanity {supply}V
.include "../models/TC4093_functional.lib"
.options method=trap reltol=1e-4
VDD vdd 0 {supply}
VIN a 0 PWL(0 0 10m {supply} 20m 0)
XG out a vdd vdd 0 TC4093_FUNC
RLOAD out 0 100meg
.control
set wr_singlescale
set wr_vecnames
tran 2u 20m 0 2u
wrdata {name}.dat v(a) v(out)
quit
.endc
.end
'''
 (OUT/(name+'.cir')).write_text(deck)
 env=os.environ.copy();env['SPICE_USERINIT']=str(HERE/'.spiceinit')
 r=subprocess.run([os.environ.get('NGSPICE') or shutil.which('ngspice') or '/private/tmp/door-alarm-tools/ngspice-install/bin/ngspice','-b',name+'.cir'],cwd=OUT,env=env,capture_output=True,text=True,timeout=30)
 (OUT/(name+'.log')).write_text(r.stdout+r.stderr)
 assert r.returncode==0 and 'aborted' not in (r.stdout+r.stderr).lower()
 a=np.genfromtxt(OUT/(name+'.dat'),names=True);cols=a.dtype.names
 t=a[cols[0]];vin=a[cols[1]];vout=a[cols[2]];hi=vout>supply/2
 edges=np.flatnonzero(hi[1:]!=hi[:-1])+1
 for edge,expected,kind in [(edges[(t[edges]<.01)][0],positive,'rising'),(edges[(t[edges]>.01)][0],negative,'falling')]:
  measured=float(vin[edge]);checks.append(dict(supply_V=supply,input_direction=kind,expected_V=expected,measured_V=measured,passed=abs(measured-expected)<.05))
 assert t[-1]>=.02-1e-12
(OUT/'model_sha256.txt').write_text(hashlib.sha256((HERE/'models/TC4093_functional.lib').read_bytes()).hexdigest())
(OUT/'summary.json').write_text(json.dumps(checks,indent=2))
print(json.dumps(checks,indent=2))
assert all(c['passed'] for c in checks)
