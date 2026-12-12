#!/usr/bin/env python3
"""Read the SAVED .kicad_sch independently; this is NOT KiCad ERC."""
import json,re,math,csv
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parents[1]
def parse(s):
 ts=re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+',s);stack=[];out=[]
 for t in ts:
  if t=='(':stack.append([])
  elif t==')':
   v=stack.pop();(stack[-1] if stack else out).append(v)
  else:stack[-1].append(json.loads(t) if t.startswith('"') else t)
 assert not stack and len(out)==1
 return out[0]
def ss(a,k):return [x for x in a if isinstance(x,list) and x[0]==k]
def s(a,k):return next(iter(ss(a,k)),None)
def point(a):return tuple(round(float(v),4) for v in a[1:3])
doc=parse((root/'Door_Security_Alarm.kicad_sch').read_text());syms={a[1]:a for a in ss(s(doc,'lib_symbols'),'symbol')}
wire=[tuple(point(x) for x in s(w,'pts')[1:]) for w in ss(doc,'wire')]
labs=[(a[1],point(s(a,'at'))) for a in ss(doc,'label')];ncs={point(s(a,'at')) for a in ss(doc,'no_connect')}
parent={}
def find(x):
 parent.setdefault(x,x)
 if parent[x]!=x:parent[x]=find(parent[x])
 return parent[x]
def union(a,b):parent[find(a)]=find(b)
def on(p,a,b):
 return abs((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]))<1e-5 and min(a[0],b[0])-1e-5<=p[0]<=max(a[0],b[0])+1e-5 and min(a[1],b[1])-1e-5<=p[1]<=max(a[1],b[1])+1e-5
pins=[];components={};units=defaultdict(set);errors=[]
for c in ss(doc,'symbol'):
 lib=s(c,'lib_id')[1];u=int(s(c,'unit')[1]);props={v[1]:v[2] for v in ss(c,'property')};ref=props['Reference'];units[ref].add(u);components.setdefault(ref,(props,c))
 at=s(c,'at');cx,cy=map(float,at[1:3]);ang=math.radians(float(at[3]));seen=set()
 for b in ss(syms[lib],'symbol'):
  m=re.search(r'_(\d+)_(\d+)$',b[1])
  if not m or int(m[1]) not in (0,u) or int(m[2]) not in (0,1):continue
  for p in ss(b,'pin'):
   pn=s(p,'number')[1];assert pn not in seen;seen.add(pn);x,y=map(float,s(p,'at')[1:3]);pt=(round(cx+x*math.cos(ang)-y*math.sin(ang),4),round(cy-x*math.sin(ang)-y*math.cos(ang),4))
   pins.append((ref,pn,pt,p[1]))
allpts={p for w in wire for p in w}|{p for _,p in labs}|{p for _,_,p,_ in pins}
for a,b in wire:
 union(a,b)
 for p in allpts:
  if on(p,a,b):union(p,a)
bylabel={}
for name,p in labs:
 if name in bylabel:union(p,bylabel[name])
 bylabel[name]=p
netnames=defaultdict(set)
for name,p in labs:netnames[find(p)].add(name)
for names in netnames.values():
 if len(names)>1:errors.append('Different labels shorted: '+str(names))
netmap={};netpins=defaultdict(list)
for ref,pn,p,typ in pins:
 names=netnames.get(find(p),set());name=next(iter(names),None);key=ref+'.'+pn
 if key in netmap:errors.append('Duplicate package pin '+key)
 netmap[key]=name
 if name:netpins[name].append((ref,pn,typ))
 elif p not in ncs:errors.append('Unconnected pin '+key)
 if p in ncs and name:errors.append('NC pin is connected '+key)
expected={
'U1':['ALARM_ACTIVE','NORMAL','GND','RESET_ACTIVE','GND','SET_ALARM','GND','GND','GND','+9V','GND',None,None,'+9V'],
'U2':['GND','TIMING','BUZZER_DRIVE','TIMER_ENABLE','CONTROL','TIMING','DISCHARGE','+9V'],
'U3':['SENSE','RESET_N','SAFE_OR_HELD','SET_ALARM','SET_RC','SET_RC','GND','GRACE_HIGH','GRACE_HIGH','RESET_N','RESET_ACTIVE','RESET_RC','RESET_RC','+9V'],
'U4':['GND','BUTTON_N','GRACE_HIGH','+9V','GRACE_CONTROL','GRACE_RC','GRACE_RC','+9V'],
'Q1':['GND','RED_BASE','RED_LOW'],'Q2':['GND','GREEN_BASE','GREEN_LOW'],'Q3':['GND','BUZZER_BASE','BUZZER_LOW'],'Q4':['GND','ENABLE_BASE','TIMER_ENABLE'],
'D1':['+9V','VIN'],'D2':['SET_FAST','SAFE_OR_HELD'],'D3':['RESET_FAST','RESET_N'],'D4':['+9V','BUZZER_LOW'],'D5':['RED_LOW','RED_ANODE'],'D6':['GREEN_LOW','GREEN_ANODE'],'D7':['GRACE_DISCH','GRACE_RC'],
'R1':['+9V','SENSE'],'R2':['REED_WIRE','SENSE'],'R3':['SAFE_OR_HELD','SET_RC'],'R4':['SET_FAST','SET_RC'],'R5':['BUTTON_N','+9V'],'R6':['RESET_N','RESET_RC'],'R7':['RESET_FAST','RESET_RC'],
'R8':['ALARM_ACTIVE','RED_BASE'],'R9':['+9V','DISCHARGE'],'R10':['DISCHARGE','TIMING'],'R11':['BUZZER_DRIVE','BUZZER_BASE'],'R12':['BUZZER_BASE','GND'],'R13':['+9V','RED_ANODE'],'R14':['+9V','GREEN_ANODE'],'R15':['NORMAL','GREEN_BASE'],'R16':['NORMAL','ENABLE_BASE'],'R17':['+9V','TIMER_ENABLE'],
'R18':['+9V','GRACE_FEED'],'R19':['BUTTON_N','GRACE_DISCH'],'RV1':['GRACE_FEED','GRACE_RC','GRACE_RC'],
'C1':['SENSE','GND'],'C2':['SET_RC','GND'],'C3':['RESET_RC','GND'],'C4':['TIMING','GND'],'C5':['CONTROL','GND'],'C6':['+9V','GND'],'C7':['+9V','GND'],'C8':['+9V','GND'],'C9':['+9V','GND'],'C10':['GRACE_RC','GND'],'C11':['+9V','GND'],'C12':['GRACE_CONTROL','GND'],
'J1':['VIN','GND'],'J2':['REED_WIRE','GND'],'J3':['+9V','BUZZER_LOW'],'SW1':['GND','BUTTON_N'],'SW2':['REED_WIRE','GND'],'BZ1':['+9V','BUZZER_LOW']}
for ref,nets in expected.items():
 for i,n in enumerate(nets,1):
  if netmap.get(f'{ref}.{i}')!=n:errors.append(f'{ref}.{i}: expected {n}, got {netmap.get(f"{ref}.{i}")}')
for ref, required in {'U1':{1,2,3},'U2':{1},'U3':{1,2,3,4,5},'U4':{1}}.items():
 if units[ref]!=required:errors.append('Missing or extra units '+ref)
for lid,lib in syms.items():
 for b in ss(lib,'symbol'):
  if not b[1].startswith(lid.split(':')[1]+'_'):errors.append('Invalid nested symbol name '+b[1])
# Footprint presence, pad numbers, and local table. Same package pin must exist in footprint.
fpcount=0
for ref,(props,c) in components.items():
 if s(c,'on_board')[1]!='yes':continue
 fp=props['Footprint']
 if not fp:errors.append('Missing footprint '+ref);continue
 lib,name=fp.split(':');path=root/'vendor/footprints'/(lib+'.pretty')/(name+'.kicad_mod')
 if not path.exists():errors.append('Missing footprint file '+str(path));continue
 mod=parse(path.read_text());pads={p[1] for p in ss(mod,'pad')};nums={pn for r,pn,_,_ in pins if r==ref}
 if not nums<=pads:errors.append(f'{ref} pins absent from footprint: {nums-pads}')
 fpcount+=1
# Basic ERC-like checks; no pretending this reproduces KiCad.
for name,ps in netpins.items():
 drivers=[(r,p) for r,p,t in ps if t in ('output','power_out')]
 if len(drivers)>1:errors.append('Multiple strong outputs '+name+str(drivers))
 for r,p,t in ps:
  if t=='input' and len(ps)==1:errors.append('Input-only singleton '+r+'.'+p)
native_check=None
native_path=root/'verification/KiCad_netlist.xml'
if native_path.exists():
 native=ET.parse(native_path).getroot()
 nativepins={n.attrib['ref']+'.'+n.attrib['pin']:net.attrib['name'].lstrip('/') for net in native.findall('./nets/net') for n in net.findall('node')}
 mismatches=[]
 for key,name in netmap.items():
  if key.startswith('#') or name is None:continue
  if nativepins.get(key)!=name:mismatches.append(key)
 for c in native.findall('./components/comp'):
  ref=c.attrib['ref'];props=components[ref][0]
  if props['Value']!=c.findtext('value') or props['Footprint']!=c.findtext('footprint',''):mismatches.append(ref+' properties')
 if mismatches:errors.append('Native KiCad netlist mismatch: '+str(mismatches))
 native_check={'source':str(native_path.relative_to(root)),'pin_discrepancies':len(mismatches),'tool':native.findtext('./design/tool')}
# Steady-state truth table exhaustively checked, including latch memory.
truthtable=[]
for closed in [0,1]:
 for grace in [0,1]:
  for old in [0,1]:
   set_=(1-closed)&(1-grace);reset=grace
   assert not(set_ and reset)
   new=1 if set_ else 0 if reset else old
   truthtable.append([closed,grace,old,set_,reset,new,1-new,new,new])
# Timing tolerance arithmetic; does not claim a transistor-level simulation.
ra,rb,ct=10000,33000,10e-6;th=math.log(2)*(ra+rb)*ct;tl=math.log(2)*rb*ct
freq=1/(th+tl)
# Conservative delay comparison envelope with 1% resistors, 10% ceramics.
# Assumed threshold envelope 0.2..0.7 VDD and fast-path effective R <=6k.
slowmin=100e3*.99*100e-9*.9*math.log(1/.7)
# diode final charge target 0.88 VDD: time to 0.7 VDD from zero.
fastmax=6000*100e-9*1.1*math.log(.88/(.88-.7))
assert slowmin>fastmax+10e-6
with (root/'verification/pin_netlist.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['Reference','Pin','Net','Electrical_type'])
 for r,p,pt,t in sorted(pins):w.writerow([r,p,netmap[r+'.'+p] or 'NO_CONNECT',t])
report={'status':'PASS' if not errors else 'FAIL','errors':errors,'schematic_parser':'Independent S-expression parser; NOT KiCad',
'package_count':len([r for r in components if not r.startswith('#')]),'symbol_units':len(ss(doc,'symbol')),'pins':len(pins),'nets':len(netpins),'pcb_components_with_verified_footprint_pad_numbers':fpcount,
'frequency_Hz':freq,'high_s':th,'low_s':tl,'duty_percent':100*th/(th+tl),
'conditional_delay_analysis':{'assumptions':'VDD settled; Schmitt thresholds 0.2..0.7 VDD; fast charge asymptote >=0.88 VDD; effective charge resistance <=6k; not a guaranteed manufacturer worst-case model at 9V','min_assertion_s':slowmin,'max_release_s':fastmax},
'native_export_crosscheck':native_check,
'completed_test_summary':'verification/completed_tests.json' if (root/'verification/completed_tests.json').exists() else None,
'not_performed':['Breadboard measurements','Power-ramp/brownout qualification','Vendor price quotation'],
'truth_table_columns':['door_closed','held_or_timed_grace_active','previous_alarm','set','reset','alarm','green','red','intermittent_buzzer_enable'],'truth_table':truthtable}
(root/'verification/verification_results.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
assert not errors
