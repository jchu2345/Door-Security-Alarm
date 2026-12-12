#!/usr/bin/env python3
"""Generate SPICE from KiCad's native XML export; execute ngspice and assert results.
Supplemental TC4093 project-authored comparator / event-driven memory functional model.
This is not a Toshiba vendor model. Buzzer is an assumed 300-ohm DC load.
See README.md for the selection and limitations; the released KiCad netlist remains unchanged.
"""
import argparse, csv, json, re, subprocess, os, math, random, shutil, hashlib
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; SIM=ROOT/'simulation/current_options'; RES=SIM/'results'
xml=ET.parse(ROOT/'verification/KiCad_netlist.xml').getroot()
comp={c.attrib['ref']:c.findtext('value') for c in xml.findall('./components/comp')}
canonical={'components':sorted((c.attrib['ref'],c.findtext('value'),c.findtext('footprint','')) for c in xml.findall('./components/comp')),'nets':sorted((n.attrib['ref'],n.attrib['pin'],net.attrib['name'].lstrip('/')) for net in xml.findall('./nets/net') for n in net.findall('node'))}
electrical_digest=hashlib.sha256(json.dumps(canonical,sort_keys=True).encode()).hexdigest()
model_digest=hashlib.sha256(b''.join((SIM/'models'/n).read_bytes() for n in ['TC4093_functional.lib','functional_devices.lib'])).hexdigest()
netmap={}
for net in xml.findall('./nets/net'):
 name=net.attrib['name'].lstrip('/')
 if name=='GND':name='0'
 elif name=='+9V':name='VDD'
 else:name=re.sub('[^a-zA-Z0-9_]','_',name)
 for n in net.findall('node'):netmap[(n.attrib['ref'],n.attrib['pin'])]=name

def pins(ref,seq):return ' '.join(netmap[(ref,str(i))] for i in seq)
def events_pwl(events,rise=1e-6):
 vals=[f'0 {events[0][1]}'];previous=events[0][1]
 for t,v in events[1:]:
  vals += [f'{t:.9g} {previous}',f'{t+rise:.9g} {v}'];previous=v
 return 'PWL('+' '.join(vals)+')'
def deck(case):
 name=case['name'];scale=case.get('rscale',1);cs=case.get('cscale',1);supply=case.get('supply',9)
 lines=[f'Door alarm {name}, generated from native KiCad netlist',f'* Model SHA256 {model_digest}',
 '.include "../models/TC4093_functional.lib"','.include "../models/functional_devices.lib"',
 f".options reltol=1e-4 abstol=1e-10 method={case.get('integration_method','trap')} maxord=2",
 f'VSUP VIN 0 {supply}',f'VDOOR door_ctrl 0 {events_pwl(case["door"],case.get('contact_rise',1e-6))}',f'VBUTTON button_ctrl 0 {events_pwl(case["button"],case.get('contact_rise',1e-6))}',
 'BREED REED_WIRE 0 I={V(REED_WIRE)*(1e-12+0.1*V(door_ctrl))}','BRESET BUTTON_N 0 I={V(BUTTON_N)*(1e-12+0.1*V(button_ctrl))}',
 '.model contact SW(Ron=.1 Roff=1e12 Vt=.5 Vh=.1)']
 for ref,value in comp.items():
  if ref.startswith('R'):
   val=str(case.get('trim_ohms',80000)) if ref=='RV1' else re.match(r'[0-9.]+[kKmMuU]?',value)[0]
   factor=case.get('resistor_factors',{}).get(ref,scale)
   lines.append(f'{ref} {pins(ref,[1,2])} {{{val}*{factor}}}')
  elif ref.startswith('C'):
   val=re.match(r'[0-9.]+[pnuUmM]?',value)[0]
   factor=case.get('capacitor_factors',{}).get(ref,cs if ref in ['C1','C2','C3','C4','C10'] else 1)
   lines.append(f'{ref} {pins(ref,[1,2])} {{{val}*{factor}}}')
  elif ref.startswith('Q'):
   lines.append(f'{ref} {pins(ref,[3,2,1])} Q3904')
  elif ref.startswith('D'):
   model={'D1':'DSCHOTTKY','D2':'D4148','D3':'D4148','D4':'DPOWER','D5':'DRED','D6':'DGREEN','D7':'D4148'}[ref]
   lines.append(f'{ref} {pins(ref,[2,1])} {model}')
 lines += [f'XU3A {pins("U3",[3,1,2,14,7])} TC4093_FUNC',f'XU3B {pins("U3",[4,5,6,14,7])} TC4093_FUNC',
 f'XU3C {pins("U3",[10,8,9,14,7])} TC4093_FUNC',f'XU3D {pins("U3",[11,12,13,14,7])} TC4093_FUNC',
 f'XU1A {pins("U1",[5,3,6,4,1,2,14,7])} FF4013 ROUT={case.get("cmos_rout",400)} ICSTATE={case.get("initial_alarm",0)}',
 f'XU1B {pins("U1",[9,11,8,10,13,12,14,7])} FF4013',f'XU2 {pins("U2",[1,2,3,4,5,6,7,8])} NE555_FUNC',
 f'XU4 {pins("U4",[1,2,3,4,5,6,7,8])} NE555_FUNC',
 f'RBUZZ VDD BUZZER_LOW {9/case.get("buzzer_current",.03):.9g}']
 # Align Schmitt memory with explicitly selected capacitor/node initial conditions.
 # This is only for settled-state uic tests, not a power-ramp prediction.
 if case.get('skip_op'):
  dc=case['door'][0][1]
  init={'XU3A':(0 if dc else 1,1),'XU3B':(1 if dc else 0,1 if dc else 0),'XU3C':(0,0),'XU3D':(1,1)}
  for i,line in enumerate(lines):
   key=line.split()[0]
   if key in init:
    ia,ib=init[key];lines[i]=line+f' ICA={ia} ICB={ib}'
 # Add the selected finite CMOS output resistance.

 for i,line in enumerate(lines):
  if line.startswith('XU3'):
   a=line.split();out=a[1];a[1]=out+'_drv';lines[i]=' '.join(a);lines.append(f'RGATE_{a[0]} {out}_drv {out} {case.get("gate_rout",300)}')
 if case.get('skip_op'):
  start_v=supply-.2;start_sense=.09 if case['door'][0][1] else start_v;start_set=start_v if case['door'][0][1] else 0
  lines.append(f'.ic V(VDD)={start_v} V(SENSE)={start_sense} V(SET_RC)={start_set} V(RESET_RC)={start_v} V(CONTROL)={start_v*2/3} V(GRACE_CONTROL)={start_v*2/3} V(GRACE_RC)=0')
 lines+=['.control',f'altermod Q3904 BF={case.get("bjt_beta",100)}','set wr_singlescale','set wr_vecnames',f'tran {case.get("step",250e-6):.9g} {case["stop"]} 0 {case.get("maxstep",250e-6):.9g}'+(' uic' if case.get('skip_op') else ''),
 'wrdata '+name+'.dat time v(VDD) v(SENSE) v(SAFE_OR_HELD) v(SET_ALARM) v(RESET_ACTIVE) v(ALARM_ACTIVE) v(NORMAL) v(TIMER_ENABLE) v(BUZZER_DRIVE) v(BUZZER_LOW) v(TIMING) v(RED_LOW) v(GREEN_LOW) v(BUTTON_N) v(RED_ANODE) v(GREEN_ANODE) v(GRACE_HIGH) v(GRACE_RC)',
 'quit','.endc','.end']
 return '\n'.join(lines)+'\n'

def run(case,ngspice,recheck_data=False):
 (RES/'.spiceinit').write_text((SIM/'.spiceinit').read_text())
 name=case['name'];path=RES/(name+'.cir');env=os.environ.copy();env['SPICE_USERINIT']=str(SIM/'.spiceinit')
 if recheck_data:
  assert path.read_text()==deck(case),name+': retained waveform deck differs from current case'
  log=(RES/(name+'.log')).read_text();assert 'No. of Data Rows' in log and 'aborted' not in log.lower()
 else:
  path.write_text(deck(case))
  p=subprocess.run([ngspice,'-b',str(path)],cwd=RES,env=env,text=True,capture_output=True,timeout=900)
  log=p.stdout+p.stderr;(RES/(name+'.log')).write_text(log)
  if p.returncode or not (RES/(name+'.dat')).exists():raise RuntimeError(name+': '+log[-6000:])
 data=np.genfromtxt(RES/(name+'.dat'),names=True); cols=list(data.dtype.names)
 # wrdata writes the independent scale followed by an explicitly requested time.
 arr=np.column_stack([data[x] for x in cols]);t=arr[:,0]
 keys=['time','VDD','SENSE','SAFE_OR_HELD','SET_ALARM','RESET_ACTIVE','ALARM_ACTIVE','NORMAL','TIMER_ENABLE','BUZZER_DRIVE','BUZZER_LOW','TIMING','RED_LOW','GREEN_LOW','BUTTON_N','RED_ANODE','GREEN_ANODE','GRACE_HIGH','GRACE_RC']
 d={k:arr[:,i+1] for i,k in enumerate(keys)}
 if t[-1]<case['stop']-1e-6 or 'aborted' in log.lower():raise RuntimeError(name+' incomplete simulation: '+log[-1200:])
 vdd=d['VDD'];valid=t>.08
 overlap=valid&(d['SET_ALARM']>.7*vdd)&(d['RESET_ACTIVE']>.7*vdd)
 checks=[dict(test='No simultaneous SET and RESET after settling',passed=not np.any(overlap),overlap_samples=int(np.sum(overlap)))]
 if case.get('name')=='held_reset' or case.get('name')=='interlock_worst_rc':
  sbit=d['SET_ALARM']>.5*vdd;rbit=d['RESET_ACTIVE']>.5*vdd
  gaps=[]
  for a,b in [(sbit,rbit),(rbit,sbit)]:
   falls=t[1:][a[:-1]&(~a[1:])];rises=t[1:][(~b[:-1])&b[1:]]
   for rise in rises:
    previous=falls[(falls<rise)&(falls>rise-.05)]
    if len(previous) and rise>.2:gaps.append(float(rise-previous[-1]))
  checks.append(dict(test='Positive measured SET/RESET dead time in transient model',passed=bool(gaps and min(gaps)>.001),minimum_deadtime_ms=1000*min(gaps) if gaps else None))
 for start,stop in case.get('quiet_grace_windows',[]):
  mask=(t>=start)&(t<=stop)
  ok=bool(np.any(mask) and np.all(d['ALARM_ACTIVE'][mask]<.3*vdd[mask]) and np.all(d['SET_ALARM'][mask]<.3*vdd[mask]) and np.all(d['RESET_ACTIVE'][mask]>.7*vdd[mask]) and np.all(d['BUZZER_DRIVE'][mask]<.3) and np.max(abs(vdd[mask]-d['BUZZER_LOW'][mask]))<.01)
  checks.append(dict(test='Held button or timed grace continuously inhibits SET and silences buzzer',passed=ok,start_s=start,stop_s=stop))
 for start,stop in case.get('quiet_windows',[]):
  mask=(t>=start)&(t<=stop)
  ok=bool(np.any(mask) and np.all(d['ALARM_ACTIVE'][mask]<.3*vdd[mask]) and np.all(d['BUZZER_DRIVE'][mask]<.3) and np.max(abs(vdd[mask]-d['BUZZER_LOW'][mask]))<.01)
  checks.append(dict(test='Door closed before expiry stays continuously quiet',passed=ok,start_s=start,stop_s=stop))
 for setting in case.get('measure_delays',[]):
  release=setting['release'];g=d['GRACE_HIGH']>.5*vdd
  falls=t[1:][g[:-1]&(~g[1:])];falls=falls[(falls>release)&(falls<release+5)]
  delay=float(falls[0]-release) if len(falls) else None
  checks.append(dict(test='RESET release grace duration in calibrated range',passed=bool(delay is not None and setting.get('min_s',3.0)<=delay<=setting.get('max_s',3.35)),release_s=release,grace_delay_s=delay,trim_ohms=case.get('trim_ohms',80000)))
  if setting.get('alarm_expected'):
   bit=d['ALARM_ACTIVE']>.5*vdd;rises=t[1:][(~bit[:-1])&bit[1:]];rises=rises[(rises>release)&(rises<release+5)]
   adelay=float(rises[0]-release) if len(rises) else None
   checks.append(dict(test='Open door alarms only after more than 3 seconds from RESET release',passed=bool(adelay is not None and 3.0<=adelay<=3.4),release_to_alarm_s=adelay))
 for opened in case.get('ordinary_openings',[]):
  bit=d['ALARM_ACTIVE']>.5*vdd;rises=t[1:][(~bit[:-1])&bit[1:]];rises=rises[(rises>opened)&(rises<opened+.1)]
  latency=float(rises[0]-opened) if len(rises) else None
  checks.append(dict(test='Ordinary opening outside grace triggers within 100ms',passed=latency is not None,opening_s=opened,response_ms=None if latency is None else 1000*latency))
 for at,expected,label in case.get('samples',[]):
  i=int(np.argmin(abs(t-at)));alarm=int(d['ALARM_ACTIVE'][i]>.7*vdd[i]);enable=d['TIMER_ENABLE'][i]>1
  ok=alarm==expected and enable==bool(expected)
  checks.append(dict(test=label,passed=bool(ok),time_s=float(t[i]),alarm=alarm,reset_enable_V=float(d['TIMER_ENABLE'][i])))
 alarm_bool=d['ALARM_ACTIVE']>.5*vdd
 stable=valid.copy()
 for edge in t[1:][np.diff(alarm_bool)]:stable &= (t<edge)|(t>edge+.001)
 normal=stable&(d['ALARM_ACTIVE']<.3*vdd)
 if np.any(normal):
  lowmax=float(np.max(d['TIMER_ENABLE'][normal]));checks.append(dict(test='NE555 reset LOW <0.3V when cleared',passed=lowmax<.3,maximum_V=lowmax))
 ired=(vdd-d['RED_ANODE'])/(3300*case.get('rscale',1))
 igreen=(vdd-d['GREEN_ANODE'])/(3300*case.get('rscale',1))
 if np.any(normal):
  checks.append(dict(test='Normal green ON red OFF buzzer OFF',passed=bool(np.min(igreen[normal])>.001 and np.max(abs(ired[normal]))<1e-5 and np.max(abs(vdd[normal]-d['BUZZER_LOW'][normal]))<.01),green_min_mA=float(1000*np.min(igreen[normal])),red_max_mA=float(1000*np.max(abs(ired[normal])))))
 active=stable&(d['ALARM_ACTIVE']>.7*vdd);on=np.zeros(t.shape,dtype=bool)
 if np.any(active):
  checks.append(dict(test='Alarm red ON green OFF',passed=bool(np.min(ired[active])>.001 and np.max(abs(igreen[active]))<1e-5),red_min_mA=float(1000*np.min(ired[active])),green_max_mA=float(1000*np.max(abs(igreen[active])))));on=active&(d['BUZZER_DRIVE']>2)
 if np.any(on):
  # Adaptive points cluster at switching edges. Check every settled-on sample,
  # allowing the same 1ms switching interval used for the latch-state checks.
  drive_on=d['BUZZER_DRIVE']>2;settled_on=on.copy()
  for edge in t[1:][(~drive_on[:-1])&drive_on[1:]]:settled_on &= (t<edge)|(t>edge+.001)
  assert np.any(settled_on)
  vce=float(np.quantile(d['BUZZER_LOW'][settled_on],.99));maximum=float(np.max(d['BUZZER_LOW'][settled_on]))
  checks.append(dict(test='Buzzer driver settled saturation <0.3V',passed=maximum<.3,collector_99percent_V=vce,maximum_settled_collector_V=maximum,output_edge_allowance_ms=1))
 for start,stop in case.get('oscillation_windows',[]):
  mask=(t>=start)&(t<=stop);tt=t[mask];yy=d['BUZZER_DRIVE'][mask]>2
  rises=tt[1:][(~yy[:-1])&yy[1:]];falls=tt[1:][yy[:-1]&(~yy[1:])]
  if len(rises)>=2:
   period=float(np.median(np.diff(rises)));f=1/period;highs=[float(falls[falls>r][0]-r) for r in rises if np.any(falls>r)];duty=float(np.median(highs))/period
   checks.append(dict(test='Astable oscillation frequency and duty',passed=(case.get('min_hz',1.45)<f<case.get('max_hz',2.55) and .50<duty<.65),frequency_Hz=f,duty_percent=100*duty,period_s=period))
  else:checks.append(dict(test='Astable oscillation present',passed=False,rising_edges=len(rises)))
 out=dict(name=name,passed=all(c['passed'] for c in checks),samples=len(t),checks=checks,case=case,electrical_design_sha256=electrical_digest,simulation_models_sha256=model_digest)
 (RES/(name+'_summary.json')).write_text(json.dumps(out,indent=2));return out,(t,d)

CASES=[
 dict(name='required_sequence',stop=20,door=[(0,1),(4,0),(6,1),(10.3,0),(15,1)],button=[(0,0),(.15,1),(.35,0),(6.5,1),(6.7,0),(10.8,1),(11,0),(15.5,1),(15.7,0)],samples=[(3.8,0,'Initialization grace finished'),(4.2,1,'Ordinary opening alarms immediately'),(6.3,1,'Closing alone retains alarm'),(7,0,'RESET clears and starts grace'),(9.5,0,'Door closed after grace stays quiet'),(10.5,1,'Next ordinary opening alarms'),(11.2,0,'Open-door RESET clears'),(13.9,0,'Still quiet before 3 seconds'),(14.4,1,'Open door alarms after grace'),(15.3,1,'Reclosing retains alarm'),(16,0,'RESET clears again')],oscillation_windows=[(4.3,5.9)],quiet_grace_windows=[(.2,3.2),(6.6,9.5),(10.9,13.95)],measure_delays=[{'release':11,'alarm_expected':True}],ordinary_openings=[4,10.3]),
 dict(name='held_reset',stop=9.4,maxstep=100e-6,door=[(0,1),(1,0),(2,1),(3,0),(7.2,1)],button=[(0,0),(.1,1),(3.5,0),(7,1),(7.3,0)],samples=[(.2,0,'Initialization'),(1.2,0,'Held RESET suppresses opening'),(3.2,0,'Holding longer than 3s stays quiet'),(6.4,0,'Release grace has not yet expired'),(6.9,1,'Open door alarms after grace'),(7.15,0,'RESET silences active alarm'),(8.5,0,'Closing then releasing stays quiet')],quiet_grace_windows=[(.2,6.45),(7.1,9.3)],measure_delays=[{'release':3.5,'alarm_expected':True}]),
 dict(name='bounce',stop=4.7,maxstep=100e-6,door=[(0,1),(.3,0),(.3005,1),(.301,0),(.3016,1),(.3021,0),(.7,1),(.7005,0),(.701,1)],button=[(0,0),(.9,1),(.9005,0),(.901,1),(.902,0),(.903,1),(1.1,0)],samples=[(.2,0,'Selected cleared initial state'),(.4,1,'Ordinary opening bounce alarms'),(.8,1,'Closing bounce retains alarm'),(1.2,0,'RESET bounce clears'),(4.5,0,'Closed after grace stays quiet')],quiet_grace_windows=[(1,4)],measure_delays=[{'release':1.1}],ordinary_openings=[.3021]),
 dict(name='slow_timing_high_load',stop=9,supply=8.5,rscale=1.01,cscale=1.2,cmos_rout=1000,trim_ohms=40000,door=[(0,1),(.5,0)],button=[(0,0),(4.5,1),(4.7,0)],samples=[(.3,0,'Selected initial normal'),(.7,1,'Low supply ordinary alarm'),(7.6,0,'Low supply before 3 seconds'),(8.2,1,'Low supply calibrated grace expired')],oscillation_windows=[(1,4.3)],quiet_grace_windows=[(4.6,7.65)],measure_delays=[{'release':4.7,'alarm_expected':True}],ordinary_openings=[.5]),
 dict(name='fast_timing',stop=8.8,supply=9.5,rscale=.99,cscale=.8,trim_ohms=160000,door=[(0,1),(.5,0)],button=[(0,0),(4.5,1),(4.7,0)],samples=[(.3,0,'Selected initial normal'),(.7,1,'High supply ordinary alarm'),(7.6,0,'High supply before 3 seconds'),(8.2,1,'High supply calibrated grace expired')],oscillation_windows=[(1,4.3)],quiet_grace_windows=[(4.6,7.65)],measure_delays=[{'release':4.7,'alarm_expected':True}],ordinary_openings=[.5]),
]
CASES.append(dict(CASES[1],name='interlock_worst_rc',supply=8.5,gate_rout=5000,cmos_rout=1000,bjt_beta=50,resistor_factors={'R3':.99,'R6':.99,'R4':1.01,'R7':1.01},capacitor_factors={'C1':1.1,'C2':1.1,'C3':.9}))
CASES.append(dict(name='initial_alarm_state',stop=4.5,initial_alarm=1,skip_op=True,door=[(0,1),(4,0)],button=[(0,0),(.15,1),(.35,0)],samples=[(.1,1,'Possible initial alarm state'),(.4,0,'Manual RESET clears'),(3.3,0,'Startup release grace'),(4.2,1,'Ordinary opening after initialization')],measure_delays=[{'release':.35}],ordinary_openings=[4]))
CASES.append(dict(name='door_open_initially',stop=4.9,skip_op=True,door=[(0,0),(4,1)],button=[(0,0),(.15,1),(.35,0),(4.3,1),(4.5,0)],samples=[(.1,1,'Initially open door sets alarm'),(.25,0,'RESET silences initially open door'),(3.2,0,'Open door quiet during grace'),(3.8,1,'Open door re-alarms after grace'),(4.2,1,'Closing retains alarm'),(4.7,0,'RESET clears')],quiet_grace_windows=[(.22,3.3)],measure_delays=[{'release':.35,'alarm_expected':True}]))
# Event spacing is greater than the complete calibrated grace, so sampled
# reference states do not depend on an exact numerical RC threshold.
rng=random.Random(40134093);dc,held,alarm=1,0,0;doors=[(0,1)];buttons=[(0,0)];samples=[]
for i in range(30):
 t=.35+4.5*i
 if not held and not dc:alarm=1
 new_dc=rng.randrange(2);new_held=rng.randrange(2)
 if new_held or (held and not new_held):alarm=0
 elif not new_dc:alarm=1
 dc,held=new_dc,new_held;doors.append((t,dc));buttons.append((t,held));samples.append((t+.2,alarm,f'Random door/RESET action {i+1}'))
CASES.append(dict(name='randomized_sequence',stop=132,door=doors,button=buttons,samples=samples,maxstep=500e-6,step=500e-6,integration_method='trap'))
CASES.append(dict(name='bypass_contact_bounce',stop=5,maxstep=100e-6,door=[(0,1),(.3,0),(.3005,1),(.301,0),(.302,1),(.303,0),(.65,1),(.6505,0),(.651,1),(.652,0),(.653,1),(4.5,0)],button=[(0,0),(.1,1),(.9,0),(.9005,1),(.901,0),(.902,1),(.903,0)],samples=[(.4,0,'Opening bounce suppressed while held'),(.8,0,'Closing bounce suppressed while held'),(3.7,0,'Release bounce retains grace'),(4.2,0,'Closed after grace remains quiet'),(4.7,1,'Next ordinary opening alarms')],quiet_grace_windows=[(.2,3.8)],measure_delays=[{'release':.903}],ordinary_openings=[4.5]))
CASES.append(dict(name='simultaneous_button_door',stop=9,maxstep=100e-6,door=[(0,1),(.3,0),(4.5,1),(8.2,0)],button=[(0,0),(.3,1),(.8,0),(4.5,1),(4.7,0)],samples=[(.5,0,'Simultaneous press and opening stays quiet'),(3.7,0,'Open door within release grace'),(4.2,1,'Open door after grace alarms'),(4.6,0,'Simultaneous press and closing resets'),(8,0,'Closed after grace stays quiet'),(8.4,1,'Ordinary opening alarms')],quiet_grace_windows=[(.4,3.75)],measure_delays=[{'release':.8,'alarm_expected':True}],ordinary_openings=[8.2]))
CASES.append(dict(name='close_within_grace',stop=5,maxstep=100e-6,door=[(0,1),(.3,0),(2.5,1),(4.5,0)],button=[(0,0),(.1,1),(.5,0)],samples=[(.6,0,'Release starts grace'),(2.4,0,'Still quiet before closing'),(3.8,0,'Closed before expiry cancels intrusion'),(4.7,1,'Later ordinary opening alarms immediately')],quiet_grace_windows=[(.2,3.45)],quiet_windows=[(.2,4.3)],measure_delays=[{'release':.5}],ordinary_openings=[4.5]))
CASES.append(dict(name='restart_grace',stop=6.5,maxstep=100e-6,door=[(0,1),(.3,0)],button=[(0,0),(.1,1),(.5,0),(2.5,1),(2.8,0)],samples=[(.6,0,'First release starts grace'),(3.8,0,'Repeated RESET restarts grace'),(5.7,0,'Still quiet within restarted grace'),(6.2,1,'Open door alarms after restarted grace')],quiet_grace_windows=[(.2,5.75)],measure_delays=[{'release':2.8,'alarm_expected':True}]))
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--ngspice',default=os.environ.get('NGSPICE') or shutil.which('ngspice') or '/private/tmp/door-alarm-tools/ngspice-install/bin/ngspice');ap.add_argument('--case');ap.add_argument('--skip-case',action='append',default=[]);ap.add_argument('--reuse-passed',action='store_true');ap.add_argument('--recheck-data',action='store_true');a=ap.parse_args();out=[]
 for c in CASES:
  if a.case and c['name']!=a.case:continue
  if c['name'] in a.skip_case:continue
  result_path=RES/(c['name']+'_summary.json')
  if a.reuse_passed and not a.recheck_data and result_path.exists():
   previous=json.loads(result_path.read_text())
   same_case=json.loads(json.dumps(c))==previous.get('case')
   if same_case and previous.get('passed') and previous.get('electrical_design_sha256')==electrical_digest and previous.get('simulation_models_sha256')==model_digest:
    out.append(previous);print(json.dumps({'name':c['name'],'reused_passed_result':True}),flush=True);continue
  r,_=run(c,a.ngspice,recheck_data=a.recheck_data);out.append(r);print(json.dumps(r),flush=True)
 if not a.case:(RES/'simulation_summary.json').write_text(json.dumps(out,indent=2))
 if not all(r['passed'] for r in out):raise SystemExit(1)
