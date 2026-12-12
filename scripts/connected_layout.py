"""Placement/routing data executed by generate_design.py; every signal is wired."""
old=json.loads((ROOT/'verification/design_model.json').read_text())
# Revision 1.4: one active-low RESET button triggers and holds a separate
# monostable. U3C inverts its output, retaining the SET/RESET dead-time paths.
renames={'DOOR_CLOSED':'SAFE_OR_HELD','DOOR_OPEN':'SET_ALARM','RESET_ALLOWED':'RESET_ACTIVE','RESET_BUTTON':'BUTTON_N'}
for c in old['components']:
 c['nets']={p:renames.get(n,n) for p,n in c['nets'].items()}
 if c['ref']=='U3' and c['u']==1:c['nets']['2']='RESET_N'
 if c['ref']=='U3' and c['u']==3:c['nets'].update({'8':'GRACE_HIGH','9':'GRACE_HIGH'})
 if c['ref']=='R5':c['value']='10k';c['nets']={'1':'BUTTON_N','2':'+9V'}
 if c['ref']=='SW1':c['nets']={'1':'GND','2':'BUTTON_N'}
 if c['ref']=='SW1':c['value']='RESET/BYPASS'
definitions={(c['ref'],c['u']):c for c in old['components']}
def place(ref,x,y,rot=0,u=1):
    c=definitions[(ref,u)]
    return add(c['k'],ref,c['value'],x,y,c['nets'],u=u,rot=rot,fp=c['footprint'])
# Continuous upper signal path and lower interlock. All component values retained.
place('R1',60,75);place('R2',30,105,90);place('C1',60,150)
place('SW2',20,150,270);place('J2',50,165)
place('U3',100,105,u=1);place('R3',155,105,90);place('D2',135,75,180);place('R4',160,75,90);place('C2',190,140);place('U3',225,105,u=2)
place('U1',280,130,u=1);place('R16',325,155,90);place('Q4',355.6,155);place('R17',358.14,80)
place('U2',410,125);place('R9',450,70);place('R10',450,105);place('C4',450,155);place('C5',390,165)
place('R11',470,120,90);place('Q3',515,120);place('R12',500,155);place('D4',490,80,270);place('BZ1',545,80);place('J3',565,75)
place('SW1',40,230);place('R5',65,280);place('U3',115,255,u=3);place('R6',160,255,90);place('D3',135,225,180);place('R7',160,225,90);place('C3',190,300);place('U3',225,255,u=4)
add('555','U4','NE555P',snap(235),snap(190),{1:'GND',2:'BUTTON_N',3:'GRACE_HIGH',4:'+9V',5:'GRACE_CONTROL',6:'GRACE_RC',7:'GRACE_RC',8:'+9V'})
add('R','R18','220k 1%',snap(315),snap(70),{1:'+9V',2:'GRACE_FEED'})
add('Pot','RV1','200k trim',snap(315),snap(100),{1:'GRACE_FEED',2:'GRACE_RC',3:'GRACE_RC'})
add('R','R19','1k',snap(265),snap(210),{1:'BUTTON_N',2:'GRACE_DISCH'},rot=90)
add('D','D7','1N4148',snap(290),snap(210),{1:'GRACE_DISCH',2:'GRACE_RC'})
add('CP','C10','10u / 16V',snap(315),snap(175),{1:'GRACE_RC',2:'GND'})
add('C','C11','100n',snap(335),snap(175),{1:'+9V',2:'GND'})
add('C','C12','10n',snap(230),snap(225),{1:'GRACE_CONTROL',2:'GND'})
place('R13',350,220);place('D5',350,240,90);place('Q1',350,260);place('R8',325,260,90)
place('R14',440,220);place('D6',440,240,90);place('Q2',440,260);place('R15',410,260,90)
place('J1',30,325);place('D1',70,305,180);place('C6',110,340);place('C7',150,340);place('U1',185,340,u=3);place('C8',250,340);place('C9',290,340);place('U3',325,340,u=5);place('U1',380,340,u=2)
place('#FLG01',125,315);place('#FLG02',125,360);place('#FLG03',45,305)
wires.clear();labels.clear();ncs.clear();routed=[]
pinmap={}
for c in comps:
 for p in pins(c['k'],c['u']):
  pn=sub(p,'number')[1];at=sub(p,'at');xy=trans(c,float(at[1]),float(at[2]));pinmap[c['ref']+'.'+pn]=(xy,c['nets'][pn])
  if c['nets'][pn] is None:ncs.append(xy)
def P(x,y):return (snap(x),snap(y))
def X(ref):return pinmap[ref][0][0]
def Y(ref):return pinmap[ref][0][1]
def route(net,*points):
 pts=[]
 for p in points:
  if isinstance(p,str):
   xy,n=pinmap[p];assert n==net,(p,n,net);pts.append(xy)
  else:pts.append((round(p[0],4),round(p[1],4)))
 for a,b in zip(pts,pts[1:]):
  assert a[0]==b[0] or a[1]==b[1],('Diagonal',net,a,b)
  if a!=b:routed.append((a,b,net))
# Three visible ground rails and a continuous protected supply perimeter.
VP=snap(40);GL=snap(190);GI=snap(280);GP=snap(360);PL=snap(315);PI=snap(205)
route('+9V',P(60,40),P(575,40),P(575,315),P(85,315))
route('+9V',P(575,205),(X('R13.1'),PI))
route('GND',P(20,190),P(210,190),P(210,235),P(275,235),P(275,190),P(580,190),P(580,360),P(15,360))
route('GND',(X('Q1.1'),GI),P(580,280))
# Sensor contact, connector, pull-up, input capacitor and gated Schmitt input.
route('+9V','R1.1',(X('R1.1'),VP))
route('SENSE','R1.2',(X('R1.2'),Y('R2.2')),'R2.2')
route('SENSE',(X('R1.2'),Y('R2.2')),'C1.1')
route('SENSE',(X('R1.2'),Y('R2.2')),P(84,105),(snap(84),Y('U3.1')),'U3.1')
route('GND','C1.2',(X('C1.2'),GL))
route('REED_WIRE','R2.1',(snap(20),Y('R2.1')),'SW2.1')
route('REED_WIRE',P(20,130),P(43,130),(snap(43),Y('J2.1')),'J2.1')
route('GND','SW2.2',(X('SW2.2'),GL))
route('GND','J2.2',(X('J2.2'),GL))
# SET path: parallel resistor and diode+resistor, then RC into U3B.
route('SAFE_OR_HELD','U3.3',P(125,105),'R3.1')
route('SAFE_OR_HELD',P(125,105),P(125,75),'D2.2')
route('SET_FAST','D2.1','R4.1')
route('SET_RC','R4.2',P(190,75),P(190,105),'R3.2')
route('SET_RC',P(190,105),'C2.1')
route('SET_RC',P(190,105),P(208,105),(snap(208),Y('U3.5')),'U3.5')
route('SET_RC','U3.5',(snap(208),Y('U3.5')),(snap(208),Y('U3.6')),'U3.6')
route('GND','C2.2',(X('C2.2'),GL))
route('SET_ALARM','U3.4',(X('U1.6'),Y('U3.4')),'U1.6')
route('GND','U1.5',(snap(265),Y('U1.5')),P(265,235))
route('GND','U1.3',(snap(265),Y('U1.3')))
# Complementary latch output drives Q4 and the normal LED with visible branches.
route('NORMAL','U1.2',(snap(297),Y('U1.2')),(snap(297),Y('R16.1')),'R16.1')
route('ENABLE_BASE','R16.2','Q4.2')
route('GND','Q4.1',(X('Q4.1'),GL))
route('+9V','R17.1',(X('R17.1'),VP))
route('TIMER_ENABLE','R17.2','Q4.3')
route('TIMER_ENABLE',(X('Q4.3'),Y('U2.4')),'U2.4')
# NE555 oscillator, including actual TRIG/THRESH loop and control bypass.
route('+9V','U2.8',(X('U2.8'),VP))
route('GND','U2.1',(X('U2.1'),GL))
route('+9V','R9.1',(X('R9.1'),VP))
route('DISCHARGE','R9.2',P(450,90),'R10.1')
route('DISCHARGE',P(450,90),P(435,90),(snap(435),Y('U2.7')),'U2.7')
route('TIMING','R10.2',P(450,145),'C4.1')
route('TIMING',P(450,145),(snap(430),snap(145)),(snap(430),Y('U2.6')),'U2.6')
route('TIMING',P(450,145),P(382,145),(snap(382),Y('U2.2')),'U2.2')
route('CONTROL','U2.5',(X('C5.1'),Y('U2.5')),'C5.1')
route('GND','C4.2',(X('C4.2'),GL))
route('GND','C5.2',(X('C5.2'),GL))
# Active buzzer, flyback diode, external connector, base drive and pull-down.
route('BUZZER_DRIVE','U2.3','R11.1')
route('BUZZER_BASE','R11.2','Q3.2')
route('BUZZER_BASE',(X('R12.1'),Y('Q3.2')),'R12.1')
route('GND','R12.2',(X('R12.2'),GL))
route('GND','Q3.1',(X('Q3.1'),GL))
route('+9V','D4.1',(X('D4.1'),VP))
route('BUZZER_LOW','D4.2',(X('D4.2'),snap(100)),(X('Q3.3'),snap(100)),'Q3.3')
route('BUZZER_LOW',(X('Q3.3'),snap(100)),P(530,100),(snap(530),Y('BZ1.2')),'BZ1.2')
route('+9V','BZ1.1',(snap(535),Y('BZ1.1')),P(535,40))
route('+9V',P(535,60),P(563,60),(snap(563),Y('J3.1')),'J3.1')
route('BUZZER_LOW','J3.2',(snap(550),Y('J3.2')),P(550,90),P(530,90))
# Active-low button: the diode path holds C10 discharged while pressed.
route('GND','SW1.1',(snap(12),Y('SW1.1')),P(12,190),P(20,190))
route('BUTTON_N','SW1.2',(X('R5.1'),Y('SW1.2')),'R5.1')
route('+9V','R5.2',P(65,315),P(85,315))
route('BUTTON_N',P(65,245),P(85,245),P(85,200),P(215,200),(snap(215),Y('U4.2')),'U4.2')
route('BUTTON_N',P(85,205),P(245,205),P(245,210),'R19.1')
route('GRACE_DISCH','R19.2','D7.1')
route('GRACE_RC','D7.2',P(305,210),P(305,160),P(315,160))
route('+9V','R18.1',(X('R18.1'),VP))
route('GRACE_FEED','R18.2','RV1.1')
route('GRACE_RC','RV1.3','C10.1')
route('GRACE_RC','RV1.2',(snap(325),Y('RV1.2')),P(325,110),(X('RV1.3'),snap(110)))
route('+9V','U4.8',P(235,170),P(255,170),P(255,40))
route('+9V','U4.4',(snap(217),Y('U4.4')),P(217,175),P(235,175))
route('GND','U4.1',(X('U4.1'),snap(235)))
route('GRACE_RC',P(315,160),P(260,160),(snap(260),Y('U4.6')),'U4.6')
route('GRACE_RC','U4.7',(snap(260),Y('U4.7')))
route('GRACE_CONTROL','U4.5',P(220,190),P(220,220),P(230,220),'C12.1')
route('GND','C12.2',(X('C12.2'),snap(235)))
route('+9V','C11.1',(X('C11.1'),VP))
route('GND','C10.2',(X('C10.2'),GL))
route('GND','C11.2',(X('C11.2'),GL))
route('GRACE_HIGH','U4.3',(snap(270),Y('U4.3')),P(270,240),P(88,240),(snap(88),Y('U3.8')),'U3.8')
route('GRACE_HIGH',(snap(88),Y('U3.8')),(snap(88),Y('U3.9')),'U3.9')
route('RESET_N','U3.10',P(125,255),'R6.1')
route('RESET_N',P(125,255),P(125,225),'D3.2')
route('RESET_N',P(125,255),P(80,255),P(80,200),P(75,200),(snap(75),Y('U3.2')),'U3.2')
route('RESET_FAST','D3.1','R7.1')
route('RESET_RC','R7.2',P(190,225),P(190,255),'R6.2')
route('RESET_RC',P(190,255),'C3.1')
route('RESET_RC',P(190,255),P(208,255),(snap(208),Y('U3.12')),'U3.12')
route('RESET_RC','U3.12',(snap(208),Y('U3.12')),(snap(208),Y('U3.13')),'U3.13')
route('GND','C3.2',(X('C3.2'),GP))
route('RESET_ACTIVE','U3.11',(X('U1.4'),Y('U3.11')),'U1.4')
# LEDs use visible resistor/diode/transistor series chains.
for rr,led,qq in [('R13','D5','Q1'),('R14','D6','Q2')]:
 route('+9V',rr+'.1',(X(rr+'.1'),PI))
 route('RED_ANODE' if led=='D5' else 'GREEN_ANODE',rr+'.2',led+'.2')
 route('RED_LOW' if led=='D5' else 'GREEN_LOW',led+'.1',(X(led+'.1'),snap(250)),(X(qq+'.3'),snap(250)),qq+'.3')
 route('GND',qq+'.1',(X(qq+'.1'),GI))
route('ALARM_ACTIVE','U1.1',(snap(307),Y('U1.1')),P(307,250),P(314,250),(snap(314),Y('R8.1')),'R8.1')
route('RED_BASE','R8.2','Q1.2')
route('NORMAL',(snap(297),Y('R16.1')),P(297,275),P(395,275),(snap(395),Y('R15.1')),'R15.1')
route('GREEN_BASE','R15.2','Q2.2')
# Power entry, local decoupling and explicit IC power units form one rail bank.
route('VIN','J1.1',(snap(20),Y('J1.1')),P(20,305),'D1.2')
route('+9V','D1.1',P(85,305),P(85,315))
route('GND','J1.2',(snap(15),Y('J1.2')),P(15,360))
for ref in ['C6','C7','C8','C9']:
 route('+9V',ref+'.1',(X(ref+'.1'),PL));route('GND',ref+'.2',(X(ref+'.2'),GP))
for ref in ['U1','U3']:
 route('+9V',ref+'.14',(X(ref+'.14'),PL));route('GND',ref+'.7',(X(ref+'.7'),GP))
route('GND','U1.8',(X('U1.8'),snap(320)),P(360,320),P(360,360))
route('GND','U1.9',(snap(360),Y('U1.9')))
route('GND','U1.11',(snap(360),Y('U1.11')))
route('+9V','U1.10',(X('U1.10'),snap(350)),P(405,350),P(405,315))
for ref,net in [('#FLG01','+9V'),('#FLG02','GND'),('#FLG03','VIN')]:
 # Flags touch their rail directly; no artificial wires or local label bridge.
 pass
# Split same-net intersections and add explicit junction dots. Foreign-net X crossings stay separate.
def on(p,a,b):
 return abs((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]))<1e-5 and min(a[0],b[0])-1e-5<=p[0]<=max(a[0],b[0])+1e-5 and min(a[1],b[1])-1e-5<=p[1]<=max(a[1],b[1])+1e-5
segments=[]
for a,b,net in routed:
 split={a,b}
 for pt,n in pinmap.values():
  if n==net and on(pt,a,b):split.add(pt)
 for c,d,n in routed:
  if n!=net:continue
  for pt in [c,d]:
   if on(pt,a,b):split.add(pt)
  if a[0]==b[0] and c[1]==d[1]:
   pt=(a[0],c[1])
   if on(pt,a,b) and on(pt,c,d):split.add(pt)
  elif a[1]==b[1] and c[0]==d[0]:
   pt=(c[0],a[1])
   if on(pt,a,b) and on(pt,c,d):split.add(pt)
 pts=sorted(split,key=lambda p:(p[0],p[1]))
 for p1,p2 in zip(pts,pts[1:]):
  if p1!=p2 and (p1,p2,net) not in segments:segments.append((p1,p2,net))
wires.extend((a,b) for a,b,net in segments)
from collections import defaultdict
connections=defaultdict(set)
for a,b,net in segments:connections[a].add(b);connections[b].add(a)
junctions=[pt for pt,near in connections.items() if len(near)>=3]
# Name each existing conductor once. Labels supplement the drawn connections.
L={'+9V':P(205,40),'GND':P(540,360),'VIN':P(50,305),'SENSE':P(66,105),'REED_WIRE':P(20,123),
'SAFE_OR_HELD':P(125,90),'SET_FAST':P(145,75),'SET_RC':P(190,120),'SET_ALARM':P(247,105),
'ALARM_ACTIVE':(snap(307),snap(217)),'NORMAL':P(297,270),'ENABLE_BASE':(snap(339),Y('R16.2')),'TIMER_ENABLE':(snap(365),Y('U2.4')),
'DISCHARGE':P(435,95),'TIMING':P(450,137),'CONTROL':P(390,158),'BUZZER_DRIVE':(snap(438),Y('U2.3')),
'BUZZER_BASE':(snap(496),Y('Q3.2')),'BUZZER_LOW':P(545,90),'BUTTON_N':P(65,245),'RESET_N':P(130,255),
'GRACE_HIGH':P(100,240),'GRACE_FEED':P(315,85),'GRACE_RC':P(315,145),'GRACE_DISCH':P(273,210),'GRACE_CONTROL':P(220,215),
'RESET_FAST':P(146,225),'RESET_RC':P(190,282),'RESET_ACTIVE':(X('U1.4'),snap(218)),
'RED_ANODE':(X('D5.2'),snap(232)),'RED_LOW':(X('Q1.3'),snap(252)),'RED_BASE':(snap(335),Y('Q1.2')),
'GREEN_ANODE':(X('D6.2'),snap(232)),'GREEN_LOW':(X('Q2.3'),snap(252)),'GREEN_BASE':(snap(423),Y('Q2.2'))}
for net,pt in L.items():
 assert any(n==net and on(pt,a,b) for a,b,n in segments),(net,pt,'label off wire')
 label(net,pt)
# Small captions, not isolated component boxes.
note('DOOR CONTACT',20,58,1.7);note('SCHMITT FILTER + SET DELAY',105,58,1.7)
note('LATCH',270,92,1.7);note('NE555 ASTABLE',395,58,1.7);note('ACTIVE BUZZER',508,58,1.7)
note('RESET / HELD BYPASS',25,215,1.7);note('RED: ALARM',340,200,1.5);note('GREEN: NORMAL',425,200,1.5)
note('RESET RELEASE: 3s DELAY',200,152,1.5)
note('RV1: adjust measured release-to-alarm delay to 3.1s.',350,389,1.3)
note('9V INPUT / DECOUPLING / IC POWER',22,294,1.7)
note('External reed + magnet: contact closes when door is closed.',22,179,1.1)
note('U1B held reset; unused outputs deliberately NC.',350,378,1.3)
note('Solid dots join wires. Crossings without a dot are not connected.',22,389,1.4)
note('After power-up: close door, then press RESET.  No PCB layout generated.',22,397,1.4)
note('Hold RESET to bypass. Release -> 3s grace. Ordinary opening after grace -> immediate alarm.',22,405,1.3)
note('RA = 10k, RB = 33k, C4 = 10u: 1.90 Hz nominal; 56.6% duty.',310,294,1.3)
