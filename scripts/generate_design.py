#!/usr/bin/env python3
"""Generate the native schematic and an honest, independent PDF preview.
Official KiCad 9 symbols are embedded without changing their electrical pins.
"""
import re, json, math, uuid, copy, csv
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def parse(s):
    toks=re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+',s); stack=[]; out=[]
    for t in toks:
        if t=='(': stack.append([])
        elif t==')':
            v=stack.pop()
            (stack[-1] if stack else out).append(v)
        else: stack[-1].append(json.loads(t) if t.startswith('"') else Atom(t))
    assert len(out)==1 and not stack
    return out[0]
class Atom(str): pass
def emit(v):
    if isinstance(v,list): return '('+' '.join(map(emit,v))+')'
    if isinstance(v,Atom): return str(v)
    return json.dumps(v,ensure_ascii=False)
def sub(v,k): return next((x for x in v if isinstance(x,list) and x[0]==k),None)
def subs(v,k): return [x for x in v if isinstance(x,list) and x[0]==k]
def uid(): return str(uuid.uuid4())
def num(x): return f'{x:.4f}'.rstrip('0').rstrip('.') or '0'
def q(s): return json.dumps(s)
def snap(x): return round(x/1.27)*1.27
libs={}
for p in (ROOT/'vendor/symbols').glob('*.kicad_sym'):
    libs[p.stem]={s[1]:s for s in subs(parse(p.read_text()),'symbol')}
def symbol(lib,name):
    s=copy.deepcopy(libs[lib][name]); ext=sub(s,'extends')
    if ext:
        parent=symbol(lib,ext[1]); parentname=parent[1]
        props={x[1]:x for x in subs(parent,'property')}
        props.update({x[1]:x for x in subs(s,'property')})
        body=[x for x in parent[2:] if not isinstance(x,list) or x[0]!='property']
        for x in body:
            if isinstance(x,list) and x[0]=='symbol': x[1]=name+x[1][len(parentname):]
        s=[Atom('symbol'),name]+list(props.values())+body
    return s
specs={'4013':('4xxx','4013'),'4093':('4xxx','HEF4093B'),'555':('Timer','NE555P'),
       'R':('Device','R'),'C':('Device','C'),'CP':('Device','C_Polarized'),
       'D':('Device','D'),'LED':('Device','LED'),'NPN':('Transistor_BJT','2N3904'),
       'J':('Connector_Generic','Conn_01x02'),'Push':('Switch','SW_Push'),
       'Reed':('Switch','SW_Reed'),'Buzz':('Device','Buzzer'),'Flag':('power','PWR_FLAG'),'Pot':('Device','R_Potentiometer')}
syms={k:symbol(*v) for k,v in specs.items()}
# Install the exact official symbols into a compact project-local library.
for k,s in syms.items():
    s[1]='DoorAlarm:'+k
    for b in subs(s,'symbol'):
        m=re.search(r'_(\d+)_(\d+)$',b[1])
        if m: b[1]=k+'_'+m[1]+'_'+m[2]
local=copy.deepcopy(list(syms.values()))
for s in local:s[1]=s[1].split(':')[1]
(ROOT/'DoorAlarm.kicad_sym').write_text('(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor")\n'+'\n'.join(emit(s) for s in local)+'\n)\n')
(ROOT/'sym-lib-table').write_text('(sym_lib_table (version 7) (lib (name "DoorAlarm") (type "KiCad") (uri "${KIPRJMOD}/DoorAlarm.kicad_sym") (options "") (descr "Official KiCad 9 symbols, project subset")))\n')
FP={'4013':'Package_DIP:DIP-14_W7.62mm','4093':'Package_DIP:DIP-14_W7.62mm','555':'Package_DIP:DIP-8_W7.62mm',
'R':'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal','C':'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm',
'CP':'Capacitor_THT:CP_Radial_D5.0mm_P2.00mm','D':'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal','LED':'LED_THT:LED_D5.0mm',
'NPN':'Package_TO_SOT_THT:TO-92_Inline','J':'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',
'Push':'','Reed':'','Buzz':'','Flag':'','Pot':'Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical'}
rootid=uid(); comps=[]; wires=[]; labels=[]; ncs=[]; notes=[]; panels=[]

def unitbody(k,u):
    for b in subs(syms[k],'symbol'):
        m=re.search(r'_(\d+)_(\d+)$',b[1])
        if m and int(m[1]) in (0,u) and int(m[2]) in (0,1):yield b

def pins(k,u):return [p for b in unitbody(k,u) for p in subs(b,'pin')]
def trans(c,x,y):
    a=math.radians(c['rot']);return (round(c['x']+x*math.cos(a)-y*math.sin(a),4),round(c['y']-x*math.sin(a)-y*math.cos(a),4))
def wire(a,b):
    if a!=b:wires.append((a,b))
def label(n,pt,just='left'):labels.append((n,pt,just))
def add(k,ref,value,x,y,nets,u=1,rot=0,fp=None):
    c=dict(k=k,ref=ref,value=value,x=snap(x),y=snap(y),rot=rot,u=u,id=uid(),nets={str(p):n for p,n in nets.items()},footprint=FP[k] if fp is None else fp)
    comps.append(c)
    for p in pins(k,u):
        pn=sub(p,'number')[1]; at=sub(p,'at'); pt=trans(c,float(at[1]),float(at[2])); n=c['nets'][pn]
        if n is None:ncs.append(pt);continue
        angle=(float(at[3])+rot)%360;dx=-math.cos(math.radians(angle));dy=math.sin(math.radians(angle))
        end=(round(pt[0]+dx*5.08,4),round(pt[1]+dy*5.08,4));wire(pt,end)
        label(n,end,'right' if dx<-.5 else 'left')
    return c

def note(t,x,y,size=1.5):notes.append((t,x,y,size))
def panel(title,x,y,w,h):panels.append((title,x,y,w,h))
exec((ROOT/'scripts/connected_layout.py').read_text())

# Native schematic, including explicit pins and instance references.
def prop(name,val,x,y,hidden=False,justify='left',size=1.15,angle=0):
    return f'(property {q(name)} {q(val)} (at {num(x)} {num(y)} {angle}) (effects (font (size {size} {size})) (justify {justify})'+(' (hide yes)' if hidden else '')+'))'
def properties(c):
    x,y=c['x'],c['y']; k=c['k']; u=c['u']; ref=c['ref']
    if ref=='U3' and u==3:px=x-5;py=y-22
    elif ref=='U3' and u==4:px=x+15;py=y-12
    elif k=='Pot':px=x-15;py=y-8
    elif ref=='SW2':px=x+5;py=y-3
    elif ref=='BZ1':px=x-5;py=y-13
    elif k=='D' and c['rot']%180==90:px=x+4.5;py=y-1.8
    elif k in ('4013','4093','555'):
        # Reference and value sit above the symbol, offset from its vertical power pins.
        px=x+9;py=y-22
    elif k=='R' and c['rot']%180==90:px=x-4;py=y-8
    elif k in ('R','C','CP','NPN','LED'):px=x+4.5;py=y-1.8
    elif k=='Flag':px=x+2;py=y-5
    elif k in ('J','Buzz'):px=x+1;py=y-10
    else:px=x;py=y-7
    return [(ref+(chr(64+u) if k in ('4013','4093') else ''),px,py,'Reference',ref),
            (c['value'],px,py+3,'Value',c['value'])]
parts=[f'(kicad_sch (version 20250114) (generator "eeschema") (uuid {rootid}) (paper "A2")',
'(title_block (title "Door Security Alarm System") (date "2026-10-15") (rev "1.4") (comment 1 "RESET held: bypass; released: 3s grace; ordinary openings immediate"))',
'(lib_symbols '+'\n'.join(emit(s) for s in syms.values())+')']
for title,x,y,w,h in panels:
    parts.append(f'(polyline (pts (xy {x} {y}) (xy {x+w} {y}) (xy {x+w} {y+h}) (xy {x} {y+h}) (xy {x} {y})) (stroke (width 0.25) (type default)) (uuid {uid()}))')
    notes.append((title,x+3,y+6,1.7))
for c in comps:
    props=properties(c)
    onboard=c['k'] not in ('Reed','Buzz','Flag')
    text=f'(symbol (lib_id "DoorAlarm:{c["k"]}") (at {num(c["x"])} {num(c["y"])} {c["rot"]}) (unit {c["u"]}) (exclude_from_sim no) (in_bom '+('no' if c['k']=='Flag' else 'yes')+') (on_board '+('yes' if onboard else 'no')+f') (dnp no) (uuid {c["id"]})'
    for _,px,py,pn,pv in props:text+=prop(pn,pv,px,py,hidden=c['k']=='Flag',angle=c['rot']%180)
    text+=prop('Footprint',c['footprint'],c['x'],c['y'],True)
    ds={'4013':'https://www.ti.com/lit/ds/symlink/cd4013b.pdf','4093':'https://www.ti.com/lit/ds/symlink/cd4093b.pdf','555':'https://www.ti.com/lit/ds/symlink/ne555.pdf','NPN':'https://www.onsemi.com/pdf/datasheet/2n3903-d.pdf','Push':'https://www.ltc.com.tw/products/swtack1275q3'}.get(c['k'],'')
    text+=prop('Datasheet',ds,c['x'],c['y'],True)
    for p in pins(c['k'],c['u']):text+=f'(pin {q(sub(p,"number")[1])} (uuid {uid()}))'
    text+=f'(instances (project "Door_Security_Alarm" (path "/{rootid}" (reference {q(c["ref"])}) (unit {c["u"]}))))'
    parts.append(text+')')
for x,y in junctions:parts.append(f'(junction (at {num(x)} {num(y)}) (diameter 0) (color 0 0 0 0) (uuid {uid()}))')
for a,b in wires:parts.append(f'(wire (pts (xy {num(a[0])} {num(a[1])}) (xy {num(b[0])} {num(b[1])})) (stroke (width 0) (type default)) (uuid {uid()}))')
for n,(x,y),j in labels:parts.append(f'(label {q(n)} (at {num(x)} {num(y)} 0) (effects (font (size 1.05 1.05)) (justify {j} bottom)) (uuid {uid()}))')
for x,y in ncs:parts.append(f'(no_connect (at {num(x)} {num(y)}) (uuid {uid()}))')
for t,x,y,size in notes:parts.append(f'(text {q(t)} (at {x} {y} 0) (effects (font (size {size} {size})) (justify left)) (uuid {uid()}))')
parts.append('(sheet_instances (path "/" (page "1"))) (embedded_fonts no))')
(ROOT/'Door_Security_Alarm.kicad_sch').write_text('\n'.join(parts)+'\n')
(ROOT/'verification/design_model.json').write_text(json.dumps(dict(rootid=rootid,components=comps,wires=wires,labels=labels),indent=2))

# Native PDF is exported by KiCad. Optional independent preview is kept separate.
import sys
if '--independent-preview' not in sys.argv:
    print('Generated',len(comps),'symbol units,',len(wires),'wires,',len(labels),'net labels.')
    raise SystemExit(0)
# Render exact library primitives and connections from the model into an independent preview.
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
P=ROOT/'verification/Door_Security_Alarm_independent_preview.pdf'; cv=canvas.Canvas(str(P),pagesize=(594*mm,420*mm))
cv.setTitle('Door Security Alarm System - schematic preview');cv.setAuthor('Door Alarm project')
def xy(x,y):return x*mm,(420-y)*mm
def line(a,b,col='#247044',width=.18):
    cv.setStrokeColor(col);cv.setLineWidth(width*mm);cv.line(*xy(*a),*xy(*b))
def txt(t,x,y,size=1.15,align='left',col='#182A3A'):
    t=t.replace('~{Q}','/Q');cv.setFillColor(col);cv.setFont('Helvetica',size*mm)
    f=cv.drawRightString if align=='right' else cv.drawCentredString if align=='center' else cv.drawString
    f(*xy(x,y),t)
for title,x,y,w,h in panels:
    cv.setStrokeColor('#A7B6BE');cv.setLineWidth(.2*mm);cv.rect(*xy(x,y+h),w*mm,h*mm,stroke=1,fill=0)
    cv.setFillColor('#F0F5F7');cv.rect(*xy(x+.2,y+9), (w-.4)*mm,8.8*mm,stroke=0,fill=1)
for c in comps:
    k,u=c['k'],c['u']; T=lambda a:trans(c,float(a[1]),float(a[2])); col='#8B2838'
    for b in unitbody(k,u):
        for g in b[2:]:
            if not isinstance(g,list):continue
            typ=g[0]
            if typ=='rectangle':
                a=T(sub(g,'start'));z=T(sub(g,'end'))
                for a1,b1 in [(a,(z[0],a[1])),((z[0],a[1]),z),(z,(a[0],z[1])),((a[0],z[1]),a)]:line(a1,b1,col)
            elif typ=='polyline':
                pts=[T(a) for a in sub(g,'pts')[1:]]
                for a,z in zip(pts,pts[1:]):line(a,z,col)
            elif typ=='circle':
                cent=T(sub(g,'center'));r=float(sub(g,'radius')[1]);cv.setStrokeColor(col);cv.setLineWidth(.18*mm);cv.circle(*xy(*cent),r*mm,stroke=1,fill=0)
            elif typ=='arc':
                # Interpolate circle arc through exact start/mid/end from official symbol.
                p1=T(sub(g,'start'));p2=T(sub(g,'mid'));p3=T(sub(g,'end'))
                ax,ay=p1;bx,by=p2;cx,cy=p3;d=2*(ax*(by-cy)+bx*(cy-ay)+cx*(ay-by))
                if abs(d)<1e-8:line(p1,p3,col);continue
                ux=((ax*ax+ay*ay)*(by-cy)+(bx*bx+by*by)*(cy-ay)+(cx*cx+cy*cy)*(ay-by))/d
                uy=((ax*ax+ay*ay)*(cx-bx)+(bx*bx+by*by)*(ax-cx)+(cx*cx+cy*cy)*(bx-ax))/d
                aa=[math.atan2(y-uy,x-ux)%(2*math.pi) for x,y in [p1,p2,p3]];delta=(aa[2]-aa[0])%(2*math.pi)
                if (aa[1]-aa[0])%(2*math.pi)>delta:delta-=2*math.pi
                r=math.hypot(ax-ux,ay-uy);pp=[(ux+r*math.cos(aa[0]+delta*i/32),uy+r*math.sin(aa[0]+delta*i/32)) for i in range(33)]
                for a,z in zip(pp,pp[1:]):line(a,z,col)
            elif typ=='text':
                a=T(sub(g,'at'));txt(g[1],a[0],a[1],1.4,'center',col)
            elif typ=='pin':
                at=sub(g,'at');a=T(at);ang=math.radians(float(at[3])+c['rot']);ln=float(sub(g,'length')[1]);dx,dy=math.cos(ang),-math.sin(ang);z=(a[0]+dx*ln,a[1]+dy*ln)
                if g[2]=='inverted':
                    r=.5;cent=(z[0]-dx*r,z[1]-dy*r);cv.setStrokeColor(col);cv.circle(*xy(*cent),r*mm,stroke=1,fill=0);z=(z[0]-dx*2*r,z[1]-dy*2*r)
                line(a,z,col)
                if g[2]=='clock':
                    line(z,(z[0]+1,z[1]+.7),col);line(z,(z[0]+1,z[1]-.7),col)
                # Show pin numbers for all pins, avoiding name/number collisions.
                mid=((a[0]+z[0])/2,(a[1]+z[1])/2)
                if k not in ('R','C','CP','D','LED','Push','Reed','Flag'):txt(sub(g,'number')[1],mid[0]+(.5 if abs(dx)<.5 else 0),mid[1]-.6,.9,'center',col)
                pn=sub(g,'name')[1]
                if k in ('4013','555') or (k=='4093' and u==5):
                    txt(pn,z[0]+dx*.9,z[1]+dy*1.4+.4,1.0,'left' if dx>.5 else 'right' if dx<-.5 else 'center',col)
    if k!='Flag':
        for visible,px,py,pn,pv in properties(c):txt(visible,px,py,1.15,col='#182A3A')
for a,b in wires:line(a,b)
for n,(x,y),j in labels:txt(n,x,y-.5,1.05,j,'#155434')
for x,y in ncs:line((x-1,y-1),(x+1,y+1),'#1D5596');line((x-1,y+1),(x+1,y-1),'#1D5596')
for t,x,y,size in notes:txt(t,x,y,size)
txt('SCHEMATIC PREVIEW  |  A2  |  Generated from embedded KiCad symbols; not a KiCad export.',13,408,1.4)
cv.showPage();cv.save()
print('Generated',len(comps),'symbol units,',len(wires),'wires,',len(labels),'net labels.')
