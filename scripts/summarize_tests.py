#!/usr/bin/env python3
"""Validate completed native-netlist/model provenance and write the test report."""
import json,hashlib
from pathlib import Path
import xml.etree.ElementTree as E
from simulate_design import CASES,deck
ROOT=Path(__file__).resolve().parents[1];RES=ROOT/'simulation/results'
r=E.parse(ROOT/'verification/KiCad_netlist.xml').getroot()
canonical={'components':sorted((c.attrib['ref'],c.findtext('value'),c.findtext('footprint','')) for c in r.findall('./components/comp')),'nets':sorted((n.attrib['ref'],n.attrib['pin'],net.attrib['name'].lstrip('/')) for net in r.findall('./nets/net') for n in net.findall('node'))}
canonical=json.loads(json.dumps(canonical));digest=hashlib.sha256(json.dumps(canonical,sort_keys=True).encode()).hexdigest()
model_digest=hashlib.sha256(b''.join((ROOT/'simulation/models'/n).read_bytes() for n in ['CD4093B_ngspice.lib','functional_devices.lib'])).hexdigest()
out=[]
for case in CASES:
 name=case['name'];d=json.loads((RES/(name+'_summary.json')).read_text())
 assert d['passed'],name
 assert d.get('electrical_design_sha256')==digest,name+': electrical topology mismatch'
 assert d.get('simulation_models_sha256')==model_digest,name+': simulation model mismatch'
 assert d['case']==json.loads(json.dumps(case)),name+': case settings mismatch'
 assert (RES/(name+'.cir')).read_text()==deck(case),name+': saved deck mismatch'
 log=(RES/(name+'.log')).read_text();assert 'aborted' not in log.lower() and 'No. of Data Rows' in log,name
 out.append(d)
erc=(ROOT/'verification/KiCad_ERC.rpt').read_text();assert 'Errors 0' in erc and 'Warnings 0' in erc
ind=json.loads((ROOT/'verification/verification_results.json').read_text());assert ind['status']=='PASS'
summary={'revision':'1.4','native_loader':'Eeschema 9.0.7','erc_errors':0,'erc_warnings':0,'simulator':'ngspice 47 with XSPICE','simulation_temperature_C':27,'simulation_cases':len(out),'simulation_checks':sum(len(d['checks']) for d in out),'all_checks_passed':True,'electrical_design_sha256':digest,'simulation_models_sha256':model_digest,'native_components':len(r.findall('./components/comp')),'native_nets_including_two_NC':len(r.findall('./nets/net')),'physical_tests_performed':False,'physical_delay_calibration_performed':False,'recommended_measured_release_to_alarm_s':3.1,'models_and_limits':'simulation/README.md'}
(ROOT/'verification/simulated_electrical_design.json').write_text(json.dumps(canonical,indent=2))
(ROOT/'verification/completed_tests.json').write_text(json.dumps(summary,indent=2))
(RES/'simulation_summary.json').write_text(json.dumps(out,indent=2))
get=lambda d,k:[c[k] for c in d['checks'] if k in c]
byname={d['name']:d for d in out}
nom=byname['required_sequence'];held=byname['held_reset'];stress=byname['interlock_worst_rc']
ordinary=[v for d in out for v in get(d,'response_ms') if v is not None]
delays=[v for d in out for v in get(d,'release_to_alarm_s') if v is not None]
low=max(v for d in out for v in get(d,'maximum_V'))
sat=max(v for d in out for v in get(d,'maximum_settled_collector_V'))
rows='\n'.join(f"| {d['name']} | {len(d['checks'])} | PASS |" for d in out)
report=f"""# Verification report

15 October 2026 - Door Security Alarm System, revision 1.4

## Result

**KiCad 9.0.7: 0 ERC errors and 0 warnings. Ngspice 47: {len(out)} completed transient scenarios, all {summary['simulation_checks']} assertions passed.** These are software results. No physical breadboard measurements or actual delay calibration have been performed.

The single-sheet revision adds U4 for a RESET release grace, using the same button. Ordinary openings outside grace still trigger promptly; holding RESET suppresses the alarm; release starts a calibrated interval a little over 3s. Closing before expiry prevents an alarm. Repressing RESET restarts the interval on its next release.

## Native schematic and provenance

- [Actual ERC report](verification/KiCad_ERC.rpt); no exclusions or suppressed violations.
- [Native KiCad XML netlist](verification/KiCad_netlist.xml): {summary['native_components']} physical parts and {summary['native_nets_including_two_NC']} nets including two deliberate NC outputs.
- Independent parsing: {ind['pins']} placed pins, {ind['nets']} named connected nets, all {ind['pcb_components_with_verified_footprint_pad_numbers']} board-mounted footprints have matching pad numbers. SW2 and BZ1 remain external at J2/J3. Native pin/value/footprint cross-check: zero discrepancies.
- The PDF is a native KiCad export, rendered and visually inspected. Every signal is visibly wired; junction dots distinguish joins from crossings.
- Every result records both native electrical and simulation-model SHA-256 before execution. The report builder verifies the current case settings and exact saved deck as well as completed logs.
- Electrical SHA-256: `{digest}`.
- Simulation-model SHA-256: `{model_digest}`.

## Completed transient scenarios

| Scenario | Checks | Result |
|---|---:|---|
{rows}

Tests include ordinary openings, latch memory, held RESET longer than 3s, release with an open/closed door, close-before-expiry cancellation, repeated RESET restarting grace, contact bounce, initial states, both LEDs, buzzer-off current, drive voltages, SET/RESET non-overlap and calibrated RC/supply variations. The randomized sequence uses 30 door/button actions separated sufficiently to include grace expiration.

## Recorded results

- Long-held RESET release to alarm: **{get(held,'release_to_alarm_s')[0]:.4f}s** at the nominal model setting, RV1 effective resistance 80k.
- All selected open-door calibrated release-to-alarm measurements: **{min(delays):.4f}-{max(delays):.4f}s**, each greater than 3s.
- Ordinary opening latency outside grace: **{min(ordinary):.3f}-{max(ordinary):.3f}ms**, each below the 100ms check.
- Slow/fast calibrated C10 cases use RV1 effective resistances **40k / 160k**, representing adjustment for the selected capacitor/supply variations. These do not establish fixed-setting accuracy over all tolerances.
- Buzzer cadence: **{get(nom,'frequency_Hz')[0]:.4f}Hz**, **{get(nom,'duty_percent')[0]:.2f}%** duty. Slow/fast cadence cases: **{get(byname['slow_timing_high_load'],'frequency_Hz')[0]:.4f}Hz / {get(byname['fast_timing'],'frequency_Hz')[0]:.4f}Hz**.
- Minimum selected SET/RESET dead time: **{get(held,'minimum_deadtime_ms')[0]:.3f}ms nominal**, **{get(stress,'minimum_deadtime_ms')[0]:.3f}ms weak-driver / unequal-RC**. No simultaneous high SET/RESET was observed after settling.
- Largest settled U2 RESET-low voltage: **{low:.4f}V** (<0.3V).
- Largest settled-on Q3 collector voltage: **{sat:.4f}V** (<0.3V). This check uses the maximum of all settled-on samples, with a 1ms allowance after every output rising edge.

![RESET release grace](simulation/results/Bypass_Operation_Waveforms.png)

![Required behaviors](simulation/results/Required_Functions_Waveforms.png)

![SET/RESET dead time](simulation/results/Interlock_Deadtime.png)

## Models and numerical limits

The adapted TI CD4093 SCHM024 model retains the vendor Schmitt threshold tables and NAND/output functions. Adaptation smooths SGN with tanh(x/0.001), removes four input dynamic-supply-current sources, and adds a 10ns feedback pole. Revision 1.4 also removes the two unloaded diagnostic sign-source outputs per input subcircuit: after the dynamic-current sources are removed, these nodes have no downstream use. These auxiliary equations appeared among the numerical failure diagnostics and were removed as redundant. Gear integration still failed the long randomized run; the completed randomized case uses trapezoidal integration with a 0.5ms maximum step. Other cases use Gear, with the same 1e-4 relative tolerance. The original TI file and failed-attempt evidence are preserved; aborted runs are not counted. All final scenarios use the same current adapted model.

CD4013 and both NE555 devices use project-authored functional macromodels with finite drive and documented threshold/reset assumptions. Discrete-device models are representative. The buzzer is a DC resistive load envelope, without an audio oscillator or acoustic model. The selected gate output resistance is 300 ohms nominal and 5k in the weak-driver case; BJT gain is reduced to 50 in that stress case. These are selected test envelopes, not qualified manufacturer extremes.

Adaptive time points cluster at transistor switching edges. An earlier count-based 99th-percentile saturation check included the first approximately 20ns of an output transition. The final check permits 1ms settling after each rising output edge and then checks the maximum collector voltage, rather than misclassifying finite switching time as the held-on saturation voltage. Complete raw traces are retained.

Supply is settled at simulation start; selected initially active cases use explicit capacitor initial conditions and skip a DC operating-point solve. This does not simulate real power ramps or brownouts. Default simulation temperature is 27C; no full statistical process/temperature qualification was performed.

## Required physical qualification

Calibrate RV1 on the breadboard to about 3.1s measured from releasing RESET to alarm with the door held open. C10 tolerance/leakage, threshold variation, diode clamping, hold duration and temperature affect delay. No uncalibrated exact 3.000s guarantee is claimed. Repeat with both short and long holds and the intended supply range. Initialize manually after power interruption and allow grace to expire before testing an ordinary opening.

Measure real SET/RESET dead time, logic levels, 555 supply spikes, Q3 saturation and buzzer current. Confirm all purchased lead orders and dimensions. Sound pressure, battery endurance, power-ramp/brownout behavior, cable interference and a physical prototype remain untested. No PCB layout was created.

The updated BOM estimate is **NT$475 including equal spares**, excluding shipping, breadboard/tools and PCB fabrication. RV1 uses the checked NT$52/two-piece listing; most other component prices remain engineering estimates. See the BOM source fields and Chinese operating/component documents.
"""
(ROOT/'Verification_Report.md').write_text(report)
print(json.dumps(summary,indent=2))
