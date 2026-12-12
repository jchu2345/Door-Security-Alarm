# Verification report

15 October 2026 - Door Security Alarm System, revision 1.4

## Result

**KiCad 9.0.7: 0 ERC errors and 0 warnings. Ngspice 47: 13 completed transient scenarios, all 212 assertions passed.** These are software results. No physical breadboard measurements or actual delay calibration have been performed.

The single-sheet revision adds U4 for a RESET release grace, using the same button. Ordinary openings outside grace still trigger promptly; holding RESET suppresses the alarm; release starts a calibrated interval a little over 3s. Closing before expiry prevents an alarm. Repressing RESET restarts the interval on its next release.

## Native schematic and provenance

- [Actual ERC report](verification/KiCad_ERC.rpt); no exclusions or suppressed violations.
- [Native KiCad XML netlist](verification/KiCad_netlist.xml): 53 physical parts and 37 nets including two deliberate NC outputs.
- Independent parsing: 150 placed pins, 35 named connected nets, all 51 board-mounted footprints have matching pad numbers. SW2 and BZ1 remain external at J2/J3. Native pin/value/footprint cross-check: zero discrepancies.
- The PDF is a native KiCad export, rendered and visually inspected. Every signal is visibly wired; junction dots distinguish joins from crossings.
- Every result records both native electrical and simulation-model SHA-256 before execution. The report builder verifies the current case settings and exact saved deck as well as completed logs.
- Electrical SHA-256: `e8a6088b4b898213bccab70ff52e8afbea3d7fed1dc0ce5232d9f29152bdf710`.
- Simulation-model SHA-256: `3634bf967c45ea9be1f11900b78e42d37b562503f3ab26db9f9cade639894ff4`.

## Completed transient scenarios

| Scenario | Checks | Result |
|---|---:|---|
| required_sequence | 24 | PASS |
| held_reset | 17 | PASS |
| bounce | 13 | PASS |
| slow_timing_high_load | 14 | PASS |
| fast_timing | 14 | PASS |
| interlock_worst_rc | 17 | PASS |
| initial_alarm_state | 11 | PASS |
| door_open_initially | 14 | PASS |
| randomized_sequence | 35 | PASS |
| bypass_contact_bounce | 13 | PASS |
| simultaneous_button_door | 15 | PASS |
| close_within_grace | 13 | PASS |
| restart_grace | 12 | PASS |

Tests include ordinary openings, latch memory, held RESET longer than 3s, release with an open/closed door, close-before-expiry cancellation, repeated RESET restarting grace, contact bounce, initial states, both LEDs, buzzer-off current, drive voltages, SET/RESET non-overlap and calibrated RC/supply variations. The randomized sequence uses 30 door/button actions separated sufficiently to include grace expiration.

## Recorded results

- Long-held RESET release to alarm: **3.1378s** at the nominal model setting, RV1 effective resistance 80k.
- All selected open-door calibrated release-to-alarm measurements: **3.1310-3.2968s**, each greater than 3s.
- Ordinary opening latency outside grace: **14.750-22.252ms**, each below the 100ms check.
- Slow/fast calibrated C10 cases use RV1 effective resistances **40k / 160k**, representing adjustment for the selected capacitor/supply variations. These do not establish fixed-setting accuracy over all tolerances.
- Buzzer cadence: **1.9027Hz**, **56.59%** duty. Slow/fast cadence cases: **1.5705Hz / 2.4018Hz**.
- Minimum selected SET/RESET dead time: **7.699ms nominal**, **6.641ms weak-driver / unequal-RC**. No simultaneous high SET/RESET was observed after settling.
- Largest settled U2 RESET-low voltage: **0.0672V** (<0.3V).
- Largest settled-on Q3 collector voltage: **0.0991V** (<0.3V). This check uses the maximum of all settled-on samples, with a 1ms allowance after every output rising edge.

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
