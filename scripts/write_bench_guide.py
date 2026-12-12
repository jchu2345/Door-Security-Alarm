#!/usr/bin/env python3
from pathlib import Path
import sys,json,re,html
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import simulate_design as sim
P=ROOT/'simulation/bench_reference'
e=json.loads((P/'expressions.json').read_text());a=np.loadtxt(P/'bench_all.dat',skiprows=1);t=a[:,0]
d={k:a[:,i+1] for i,k in enumerate(e)}
b=d['v(BUZZER_DRIVE)']>2;rises=t[1:][(~b[:-1])&b[1:]];ar=rises[(rises>5.2)&(rises<7)]
g=d['v(GRACE_HIGH)']>2;falls=t[1:][g[:-1]&(~g[1:])];expiry=falls[falls>10][0]
# Uniform time sampling avoids over-weighting adaptive samples near transitions.
windows={'N':(4,4.8),'A':(float(ar[0]),float(ar[-1])),'C':(7.35,7.75),'H':(9.7,9.9),'G':(10.005,float(expiry-.005))}
st={k:np.arange(lo,hi,1e-4) for k,(lo,hi) in windows.items()}
D={k:{x:np.interp(tt,t,z) for x,z in d.items()} for k,tt in st.items()}
for k in D:D[k]['v(0)']=np.zeros(len(st[k]))
def vec(k,n):return D[k]['v('+n+')']
def pin(ref,n):return sim.netmap[(ref,str(n))]
def pvec(k,ref,n):return vec(k,pin(ref,n))
def value(s):
 m=re.match(r'([0-9.]+)([pnuUmMkK]?)',s);return float(m[1])*{'':1,'p':1e-12,'n':1e-9,'u':1e-6,'U':1e-6,'m':1e-3,'M':1e6,'k':1e3,'K':1e3}[m[2]]
def fmt(z,unit='V'):
 lo=float(np.min(z));hi=float(np.max(z))
 if unit=='I':
  if max(abs(lo),abs(hi))<1e-7:return '≈0'
  scale=1e6 if max(abs(lo),abs(hi))<1e-3 else 1e3;u='µA' if scale==1e6 else 'mA';tol=.02 if scale==1e3 else .1
 else:scale=1;u='V';tol=.03
 lo*=scale;hi*=scale
 if abs(lo)<.0005:lo=0
 if abs(hi)<.0005:hi=0
 if hi-lo<tol:return f'{.5*(hi+lo):.3g} {u}'
 return f'{lo:.3g}～{hi:.3g} {u}'
def table(headers,rows):return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])+'\n\n'
cols=['N','A','H','G'];summary={}
for k in windows:
 summary[k]={x:{'min':float(v.min()),'max':float(v.max()),'time_mean':float(v.mean())} for x,v in D[k].items()}
(P/'all_node_statistics.json').write_text(json.dumps({'windows':windows,'statistics':summary},indent=2))
refs=set()
s='''# 門警報電路：實作電壓與電流量測表

2026-10-19｜最終接線 rev 1.4｜CD4013BE + CD4093BE + NE555P ×2 + Y213 常開磁簧開關 + OBO-35C1

這份表涵蓋所有 53 個電路圖元件、35 個已連接節點，以及 44 個 IC 腳位。數字供實作排查使用，並非每一顆實體零件的保證值。圖上的 R/C 標稱值沿用目前設計；實際零件容差依你組裝時使用的零件確認。IC 座沿用現有的，腳位編號仍以 IC 本體缺口／圓點為準。

**量電壓：電表 DC V，黑棒接電池負極／GND，紅棒接指定節點。量元件兩端壓降時，依表列方向接兩支表棒。量電流必須串聯；不可把電流檔直接跨接電池或電源軌。** 最方便的方法通常是先量電阻兩端電壓，再用 I = V/R 算電流。

本次模擬使用 9.00 V 固定電源、原 CD4093BE 模型與 1125 Ω 蜂鳴器等效負載（9 V 時 8 mA）。RV1 為 200 kΩ 可調元件，本次有效設定約 80 kΩ，與 R18 合計約 300 kΩ。OBO-35C1 使用你提供的表列 8 mA 作估算；資料頁曲線與表格有出入，所以仍以實測電流為準。聲音的 2.8 kHz 與電路控制的約 1.9 Hz 嗶聲節奏是不同的頻率。

## 先量這些位置

令 **Vs = D1 後的實際電源電壓**。9 V 電池在負載下若仍接近 9 V，Vs 約 8.5～8.8 V；本次模型約 8.80 V。所有「高」電位應跟著 Vs 變動，不是固定 9.000 V。

'''
quick=[['電池／J1','約9 V（量負載下電壓）'],['D1 後／所有 IC 電源腳','Vs，約8.5～8.8 V'],['Y213 關門導通：SENSE／U3 pin1','約0.085～0.09 V'],['Y213 開門斷開：SENSE／U3 pin1','接近 Vs'],['U1 pin1 警報輸出','正常≈0 V；警報≈Vs'],['U1 pin2 正常輸出','正常約Vs−0.3 V；警報≈0 V'],['U2 pin3 蜂鳴器驅動','正常≈0 V；警報約0 ↔ 7 V脈衝'],['U2 pin2、6／C4 正端','警報時約Vs/3 ↔ 2Vs/3（約2.9～5.9 V）'],['U2 pin4／Q4 集極','正常<0.3 V；警報為高電位，模型約4.8 V，實物可能更接近7～8 V'],['U4 pin3 緩衝輸出','平常≈0 V；按住及放開後緩衝期間約Vs−1.5 V'],['U4 pin6、7／C10 正端','按住約0.4～0.7 V；放開後上升至約2Vs/3，再快速回到低電位'],['U2、U4 pin5','約2Vs/3（約5.7～5.9 V）'],['蜂鳴器負端／Q3 集極','不響時≈Vs；響時約0.05～0.2 V'],['蜂鳴器兩端（+減−）','不響時≈0 V；響時接近Vs'],['已亮的 LED 限流電阻','壓降約6～7 V，電流約1.8～2.1 mA']]
s+=table(['位置','實作預期'],quick)
s+='''NE555 pin4 的解除 RESET 門檻上限約 1 V；它不是必須達到 Vs 的 CMOS 輸入。本次模型使用偏保守的 0.4 mA 高電位 RESET 電流，經 R17 10 kΩ 會掉約 4 V。實體電流常較小，所以 **4.8 V 不是唯一正確答案**。LED 熄滅時，其陰極／電晶體集極可能因 LED 漏電、電表負載而漂移；優先看 LED 限流電阻壓降是否接近 0 V。

## 四種主要量測狀態

- **N 正常**：門關、按鈕放開，距最後一次放開已超過3秒，警報已清除。
- **A 警報**：門開、按鈕放開且不在緩衝期，紅燈亮、蜂鳴器間歇響。範圍包含完整兩個鳴叫週期。
- **H 按住**：門開、持續按住 RESET，綠燈亮、蜂鳴器不響。
- **G 緩衝**：門開、剛放開 RESET，在約3.1秒緩衝內，綠燈亮、蜂鳴器不響。

以下精細表列的是 **標稱模型輸出**，用來查接線關係與電位高低；不要把小數末位當作實物驗收門檻。寫「a～b」代表隨時間變化，不是製造容差。未列單位的≈0代表接近0。

## 全部節點電壓（對 GND）

'''
connected=sorted(n for n in set(sim.netmap.values()) if not n.startswith('unconnected'))
def label(n):return '+9V / Vs' if n=='VDD' else 'GND' if n=='0' else n
locations={n:[] for n in connected}
for (ref,pn),n in sim.netmap.items():
 if n in locations and not ref.startswith('#'):locations[n].append(f'{ref}.{pn}')
rows=[]
for n in connected:
 vs=[]
 for k in cols:
  if (n=='RED_LOW' and k!='A') or (n=='GREEN_LOW' and k=='A'):vs.append('熄燈端：可能漂移')
  else:vs.append(fmt(vec(k,n)))
 rows.append([label(n),', '.join(locations[n][:5])]+vs)
s+=table(['節點','可量位置（元件.腳）','N正常','A警報','H按住','G緩衝'],rows)
s+='''**警報後再關門**：警報會保持，U1 pin1 仍高、蜂鳴器仍間歇響；但 SENSE 變低、SAFE_OR_HELD／SET_RC 變高、SET_ALARM 變低。這是正常的「已觸發並保持」狀態，不代表感測器失效。RESET 清除後再等緩衝結束，才回到 N。

## IC 每個腳位

數值仍以對 GND 量測。NC 腳留空，不接線；模型因第二組 CD4013 固定 RESET 而有確定輸出，但不需要量測它們。

'''
for ref in ['U1','U2','U3','U4']:
 refs.add(ref);rows=[]
 for pn in range(1,15 if ref in ['U1','U3'] else 9):
  n=pin(ref,pn)
  rows.append([pn,label(n) if not n.startswith('unconnected') else 'NC（未使用輸出）']+[fmt(vec(k,n)) if not n.startswith('unconnected') else '不接' for k in cols])
 s+='### '+ref+' — '+sim.comp[ref]+'\n\n'+table(['腳位','訊號','N','A','H','G'],rows)
s+='''IC 電流不等於每個腳位都流同一個數值：

- U1 pin1 經 R8 驅動紅燈電晶體，警報時約0.36 mA；pin2 經 R15、R16 驅動兩顆電晶體，正常時合計約0.71 mA。
- U3 邏輯輸入與 U1 SET/RESET 輸入的穩態電流很小；RC 切換時，U3 pin3／10 會短暫供應充放電電流。沒有固定不變的「每腳電流」。
- U2 pin3 在每段鳴叫期間經 R11 輸出約6.3 mA；U2 pin7 在輸出低時吸收 R9 電流，加上 C4 經 R10 的放電電流，約0.9～1.1 mA。
- U2 pin4 高電位 RESET 電流原廠表列典型0.1 mA、最大0.4 mA；低電位時可能向外流出約0.4～1.5 mA，因此 Q4 還必須吸收這一項。
- U4 pin3 主要驅動兩個 CMOS 輸入；pin7 平常排掉 R18/RV1 的約29 µA，計時結束另有 C10 的短暫放電脈衝。
- CD4013／CD4093 的實際電源腳電流包含輸出負載及切換損耗；NE555 的電源腳還包含數 mA 的晶片本身耗電。現有功能模型不完整計算所有電源路徑，因此不把其 I(VSUP) 當作實物總電流。

## 每個電阻的壓降與電流

每格寫「壓降；電流」。**方向為元件 pin1 減 pin2**，負值代表實際方向相反；RV1 以 pin1→pin2（pin2與pin3相接）計算。電流由模型節點電壓依 I=V/R 算出。1 mA=1000 µA。

'''
res={};resrows=[]
for ref in sorted((r for r in sim.comp if r.startswith('R')),key=lambda x:(x.startswith('RV'),int(re.sub(r'\D','',x)))):
 refs.add(ref);rv=80000 if ref=='RV1' else value(sim.comp[ref]);res[ref]={}
 cells=[]
 for k in cols:
  z=pvec(k,ref,1)-pvec(k,ref,2);res[ref][k]=z/rv;cells.append(fmt(z)+'；'+fmt(z/rv,'I'))
 resrows.append([ref+' '+('200k，可調；本次80k有效值' if ref=='RV1' else sim.comp[ref]),label(pin(ref,1))+' → '+label(pin(ref,2))]+cells)
s+=table(['元件／數值','pin1 → pin2','N','A','H','G'],resrows)
s+='''最方便的實測例子：R13／R14 是3.3 kΩ，量到6.6 V壓降代表約2 mA；R11 是1 kΩ，鳴叫時約6.3 V壓降代表約6.3 mA。待機時 R9 仍有電流，因為 U2 的放電腳維持導通。

## 每個電容的電壓與電流

電壓為 pin1−pin2（本圖均為節點對 GND），電流正方向為進入 pin1。每格仍是「電壓；電流」。去耦電容在穩態的直流平均電流接近0，但切換時會供應脈衝電流；表中的很小電流不是必須量得到的實物數字。

'''
rows=[]
for ref in sorted((r for r in sim.comp if r.startswith('C')),key=lambda x:int(x[1:])):
 refs.add(ref);rows.append([ref+' '+sim.comp[ref],label(pin(ref,1))]+[fmt(pvec(k,ref,1)-pvec(k,ref,2))+'；'+fmt(D[k][f'@{ref.lower()}[i]'],'I') for k in cols])
s+=table(['電容','正端節點','N','A','H','G'],rows)
s+='''C4 在警報中反覆充放電，瞬時電流約 +70～140 µA（充電）與 −90～180 µA（放電），完整週期的平均值接近0。停止警報後它經 R10 放電，因此其電壓不一定立刻歸零。

C10 在緩衝中由約0.47 V上升到約5.87 V，充電電流約28 µA下降到10 µA。計時結束經 U4 pin7 快速放電；這個短脈衝受實體555、電容ESR及佈線影響，簡化模型的峰值不適合作為實物驗收數字。C1/C2/C3 在門或按鍵切換時也有短暫充放電，i=C·dV/dt。

## 二極體與 LED

每格為「陽極−陰極電壓；陽極流向陰極電流」。負電壓代表反向偏壓。D1 是全機電源入口，表列電流欄改用總電流估算，避免把不完整的模型電源電流誤當實測目標。

'''
rows=[]
for ref in sorted((r for r in sim.comp if r.startswith('D')),key=lambda x:int(x[1:])):
 refs.add(ref);cells=[]
 for k in cols:
  if ref=='D1':cells.append(fmt(pvec(k,ref,2)-pvec(k,ref,1))+'；見全機估算')
  elif (ref=='D5' and k!='A') or (ref=='D6' and k=='A'):cells.append('熄滅，端壓可能漂移；≈0')
  else:cells.append(fmt(pvec(k,ref,2)-pvec(k,ref,1))+'；'+fmt(D[k][f'@{ref.lower()}[id]'],'I'))
 rows.append([ref+' '+sim.comp[ref],label(pin(ref,2))+' → '+label(pin(ref,1))]+cells)
s+=table(['元件','陽極 → 陰極','N','A','H','G'],rows)
s+='''D4 是蜂鳴器保護二極體，正常發聲時為反向偏壓，直流電流接近0；關斷時如有感性回掃才短暫導通。D2/D3 是 RC 快速恢復路徑，穩定後電流很小。LED 的順向壓降取決於顏色及實際料號，尤其綠色 LED 不應只接受模型的2.66 V。

## 四顆電晶體

以下 E/B/C 指實際發射極／基極／集極。圖內2N3904符號為 pin1=E、pin2=B、pin3=C；實際購買品仍依其廠牌資料表辨認腳位。表內 E 全接 GND。電流列基極 IB 與集極 IC；發射極電流大小 IE≈IB+IC。

'''
rows=[]
for ref in ['Q1','Q2','Q3','Q4']:
 refs.add(ref)
 for quantity in ['VB','VC','IB','IC','IE']:
  cells=[]
  for k in cols:
   if quantity in ['VB','VC']:
    if quantity=='VC' and ((ref=='Q1' and k!='A') or (ref=='Q2' and k=='A')):cells.append('熄燈端：可能漂移')
    else:cells.append(fmt(pvec(k,ref,2 if quantity=='VB' else 3)))
   else:cells.append(fmt(D[k][f'@{ref.lower()}[{quantity.lower()}]'] if quantity!='IE' else D[k][f'@{ref.lower()}[ib]']+D[k][f'@{ref.lower()}[ic]'],'I'))
  rows.append([ref,quantity]+cells)
s+=table(['電晶體','數值','N','A','H','G'],rows)
s+='''Q4 集極電流表採 NE555 RESET 低電位最大負載假設，所以正常狀態約2.4 mA；實際典型值可能較接近1.3 mA。Q3 的基極在模型中約0.81 V（大基極電流），實物約0.65～0.85 V都有可能。

## 蜂鳴器、開關、接頭與全機電流

'''
refs.update(['BZ1','SW1','SW2','J1','J2','J3'])
rows=[]
for ref,title in [('BZ1','蜂鳴器：正端−負端'),('SW1','按鍵：BUTTON_N對GND'),('SW2','磁簧：REED_WIRE對GND'),('J1','電源接頭：pin1−pin2'),('J2','感測接頭：pin1−pin2'),('J3','蜂鳴器接頭：pin1−pin2')]:
 cells=[]
 for k in cols:
  if ref in ['BZ1','J3']:z=vec(k,'VDD')-vec(k,'BUZZER_LOW');cur=fmt(z/1125,'I')
  elif ref in ['SW2','J2']:z=vec(k,'REED_WIRE');cur=fmt(z*.1,'I') if k=='N' else '≈0（接點開路）'
  elif ref=='SW1':z=vec(k,'BUTTON_N');cur=fmt(z*.1,'I') if k=='H' else '≈0（按鍵放開）'
  else:z=vec(k,'VIN');cur='見下方全機粗估'
  cells.append(fmt(z)+'；'+cur)
 rows.append([ref,title]+cells)
s+=table(['元件','量測方向','N','A','H','G'],rows)
A=D['A'];on=A['v(BUZZER_DRIVE)']>2;duty=float(np.mean(on));ibz=(A['v(VDD)']-A['v(BUZZER_LOW)'])/1125
freq=1/float(np.mean(np.diff(ar)))
s+=f'''蜂鳴器負載模型在鳴叫時約 **{np.mean(ibz[on])*1000:.2f} mA**，完整鳴叫週期平均約 **{np.mean(ibz)*1000:.2f} mA**；控制頻率 **{freq:.3f} Hz**，導通時間比例約 **{duty*100:.1f}%**。這是1125 Ω等效模型結果，不代表真實有源蜂鳴器的內部音頻電流波形。

以兩顆雙極型 NE555 的數 mA 自身耗電、約2 mA LED、電晶體基極電流與8 mA蜂鳴器估算：**全機待機約15～20 mA，鳴叫瞬間約25～35 mA，警報週期平均約20～30 mA**。這些是抓量級用的工程粗估，不是資料表保證範圍，也不是故障判定上下限；蜂鳴器實際電流、NE555廠牌和電池電壓都會影響它。J1正端／D1電流就是全機實際電流，應串聯電表量測。

完整電流帳要包含各支路與 IC 本身耗電。不能只加兩個 LED 或只看蜂鳴器電流；也不能把功能模型的電源源電流直接當作電池壽命計算依據，因為部分受控輸出模型不向 VDD 扣除其輸出電流。

## 建議實際量測順序

1. 斷電確認 GND、IC 缺口與腳位；沿用現有IC座時，也依IC本體腳位計數。
2. 上電先量 J1、D1後電源與所有IC的VCC/GND。
3. 關門、按一下 RESET，等待超過3秒後量 N 欄。
4. 直接開門，量 A 欄；電表對脈衝顯示的可能是平均值，示波器才能直接看到0/高電位交替。
5. 門開時按住 RESET，確認蜂鳴器兩端≈0 V，再量 H 欄。
6. 放開後觀察 C10電壓上升，超過3秒才重新警報；依實物調 RV1，目標約3.1秒。
7. 若某支路電流不對，先量其電阻壓降並計算；不要用電流檔跨接元件兩端。

## 驗證與來源

本次CD4093BE／8 mA等效負載測試完成15秒暫態模擬，**18項功能檢查全部通過**。每個連接節點及所有被動元件／電晶體電流已輸出。功能模型並非完整晶體管級模型，未實測硬體。

- [TI NE555資料表](https://www.ti.com/lit/ds/symlink/ne555.pdf)：腳位、1/3與2/3電源門檻、RESET輸入電流及自身耗電。
- [TI CD4013B資料表](https://www.ti.com/lit/ds/symlink/cd4013b.pdf)：SET／RESET與輸出邏輯。
- [TI CD4093B資料表](https://www.ti.com/lit/ds/symlink/cd4093b.pdf)：施密特NAND輸入與供電規格。
- OBO-35C1資料：你提供的規格截圖（3～30 V、9 V時表列8 mA最大、連續音）。
- 模擬與資料：`simulation/bench_reference/`；腳本：`scripts/generate_bench_reference.py`、`scripts/write_bench_guide.py`。

'''
assert refs==set(sim.comp),(sorted(set(sim.comp)-refs),sorted(refs-set(sim.comp)))
assert len(connected)==35
(ROOT/'Bench_Test_Guide_zh_TW.md').write_text(s)
(P/'coverage.json').write_text(json.dumps({'component_count':len(refs),'references':sorted(refs),'connected_nodes':len(connected),'ic_pin_count':44,'functional_checks':18,'scenario':'bench_sequence_8mA','artifact':'Bench_Test_Guide_zh_TW.md'},indent=2))
print(f'Wrote complete guide: {len(refs)} components, {len(connected)} nodes, 44 IC pins.')
