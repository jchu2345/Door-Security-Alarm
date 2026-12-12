#!/usr/bin/env python3
"""Plot recorded ngspice voltage/current data, with no reconstructed expected traces."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];RES=ROOT/'simulation/current_options/results'

def load(name):
 p=RES/(name+'.dat')
 if not p.exists():p=RES/(name+'.dat.gz')
 a=np.genfromtxt(p,names=True)
 return {n:a[n] for n in a.dtype.names}
def event_trace(case,key,t):
 events=case[key];v=np.full(t.shape,events[0][1],dtype=float)
 for at,value in events[1:]:v[t>=at+1e-6]=value
 return v
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'})
r=json.loads((RES/'required_sequence_summary.json').read_text());d=load('required_sequence');t=d['time'];case=r['case']
fig,ax=plt.subplots(5,1,figsize=(12,9),sharex=True,layout='constrained')
fig.suptitle('Current options: TC4093 functional proxy / Y213 / 30mA buzzer load',fontsize=16,fontweight='bold')
ax[0].step(t,1-event_trace(case,'door',t),where='post',color='#334e68',label='Door open');ax[0].set_ylabel('Door open');ax[0].set_yticks([0,1],['No','Yes'])
ax[1].step(t,event_trace(case,'button',t),where='post',color='#8c5a17');ax[1].set_ylabel('RESET / BYPASS');ax[1].set_yticks([0,1],['Released','Pressed'])
ax[2].plot(t,d['vALARM_ACTIVE'],color='#c43838',label='ALARM_ACTIVE');ax[2].plot(t,d['vTIMER_ENABLE'],color='#9467bd',alpha=.8,label='NE555 RESET pin');ax[2].set_ylabel('Voltage (V)');ax[2].legend(loc='upper right',ncol=2)
iv=(d['vVDD']-d['vRED_ANODE'])/3.3;ig=(d['vVDD']-d['vGREEN_ANODE'])/3.3
ax[3].plot(t,iv,color='#c43838',label='Red LED');ax[3].plot(t,ig,color='#168454',label='Green LED');ax[3].set_ylabel('LED current\n(mA)');ax[3].legend(loc='upper right',ncol=2)
ib=(d['vVDD']-d['vBUZZER_LOW'])/.3
ax[4].plot(t,ib,color='#2563a5',linewidth=.9);ax[4].set_ylabel('Buzzer load\ncurrent (mA)');ax[4].set_xlabel('Simulation time (s)')
for a in ax:a.grid(alpha=.18);a.set_xlim(0,20)
for x,label in [(4,'Ordinary open'),(6,'Close: alarm retained'),(11,'RESET release: grace'),(14.14,'Grace expires: alarm')]:
 ax[0].axvline(x,color='#a0a0a0',lw=.6,ls=':');ax[0].text(x+.03,.35,label,rotation=25,ha='left',va='center',fontsize=8)
fig.text(.01,-.025,'TC4093 typical-threshold proxy; OBO-35C1 current unconfirmed; no physical measurements.',fontsize=9)
fig.savefig(RES/'Required_Functions_Waveforms.png',dpi=170,bbox_inches='tight');plt.close(fig)

r=json.loads((RES/'held_reset_summary.json').read_text());d=load('held_reset');t=d['time'];grace=d['vGRACE_HIGH']>.5*d['vVDD'];falls=t[1:][grace[:-1]&(~grace[1:])];edge=falls[falls>3.5][0];mask=(t>edge-.004)&(t<edge+.025)
fig,ax=plt.subplots(2,1,figsize=(11,5.8),sharex=True,layout='constrained');fig.suptitle('SET / RESET interlock - grace expires with the door open',fontweight='bold')
ax[0].plot(t[mask]*1000,d['vGRACE_HIGH'][mask],label='U4 output: GRACE_HIGH',color='#334e68');ax[0].set_ylabel('Voltage (V)');ax[0].legend()
ax[1].plot(t[mask]*1000,d['vRESET_ACTIVE'][mask],label='U1 pin 4: RESET',color='#9467bd');ax[1].plot(t[mask]*1000,d['vSET_ALARM'][mask],label='U1 pin 6: SET',color='#c43838');ax[1].set_ylabel('Voltage (V)');ax[1].set_xlabel('Simulation time (ms)');ax[1].legend()
for a in ax:a.grid(alpha=.2)
fig.savefig(RES/'Interlock_Deadtime.png',dpi=170,bbox_inches='tight');plt.close(fig)
fig,ax=plt.subplots(5,1,figsize=(12,9),sharex=True,layout='constrained')
fig.suptitle('One RESET button - held bypass and calibrated 3-second release grace',fontweight='bold',fontsize=14)
case=r['case']
ax[0].step(t,1-event_trace(case,'door',t),where='post',color='#334e68');ax[0].set_ylabel('Door open');ax[0].set_yticks([0,1],['No','Yes'])
ax[1].step(t,event_trace(case,'button',t),where='post',color='#8c5a17');ax[1].set_ylabel('RESET');ax[1].set_yticks([0,1],['Released','Held'])
ax[2].plot(t,d['vGRACE_HIGH'],color='#9467bd');ax[2].set_ylabel('Held / grace (V)')
ax[3].plot(t,d['vALARM_ACTIVE'],color='#c43838');ax[3].set_ylabel('Alarm latch (V)')
ax[4].plot(t,(d['vVDD']-d['vBUZZER_LOW'])/.3,color='#2563a5');ax[4].set_ylabel('Buzzer load (mA)');ax[4].set_xlabel('Simulation time (s)')
for a in ax:
 a.grid(alpha=.2);a.set_xlim(0,9.4);a.axvspan(3.5,edge,color='#f6c453',alpha=.15)
for at,label in [(1,'Open while held: quiet'),(3.5,'Release: grace starts'),(edge,'Grace expires: alarm')]:
 ax[0].axvline(at,color='#999999',ls=':',lw=.7);ax[0].text(at+.03,.3,label,rotation=20,fontsize=8)
fig.text(.01,-.025,'Software simulation only. The physical delay must be calibrated with RV1; the buzzer is represented by a DC load.',fontsize=9)
fig.savefig(RES/'Bypass_Operation_Waveforms.png',dpi=170,bbox_inches='tight');plt.close(fig)
print('Rendered three figures from ngspice data.')
