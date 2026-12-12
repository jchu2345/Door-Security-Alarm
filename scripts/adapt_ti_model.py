#!/usr/bin/env python3
"""Numerical adaptation for ngspice; preserve the unmodified TI original."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
s=(ROOT/'simulation/models/CD4093B.lib').read_text().replace('SGN(', 'TI_SGN(')
s='* ngspice adaptation: sign smoothing, no input dynamic-current sources, 10ns feedback pole.\n* Original CD4093B.lib and vendor archive retained unchanged.\n.func TI_SGN(x) {tanh(x/0.001)}\n'+s
out=[];skip=False
for line in s.splitlines():
 if line.startswith(('ESWITCH ','ESWITCH1 ')):
  out.append('* Omitted unloaded diagnostic sign-source output; it has no downstream use.');continue
 if line.startswith(('GICCVA ','GICCVB ','GICCVC ','GICCVD ')):
  skip=True;out.append('* Omitted input dynamic-supply-current source for ngspice contact steps.');continue
 if skip and line.startswith('+'):continue
 skip=False;out.append(line)
s='\n'.join(out)+'\n'
assert 'V(VSWITCH' not in s and 'V(VSWITCH1' not in s, 'Diagnostic output unexpectedly feeds another device'
s=s.replace('ROUT CURR_OUT VEE 1','ROUT CURR_OUT VEE 1\n* 10ns internal pole breaks algebraic Schmitt feedback for ngspice.\nCHYST CURR_OUT VEE 10n')
(ROOT/'simulation/models/CD4093B_ngspice.lib').write_text(s)
