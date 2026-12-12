# Door Security Alarm System

Revision 1.4 - 15 October 2026

## Design and verification status

This is a pure hardware, four-IC design using CD4013BE, two NE555P timers and CD4093BE at a common protected supply of approximately 8.6-8.8V from a 9V input. There is no processor or firmware. It is intended for a university breadboard demonstration followed by PCB development.

The native KiCad 9+ schematic is editable and contains embedded symbols. Project-local symbol and through-hole footprint libraries are included. Every on-board component has a footprint; the reed switch and buzzer are external devices connected through J2 and J3. No PCB layout was created.

**KiCad 9.0.7 loaded the schematic and completed ERC with 0 errors and 0 warnings. Ngspice 47 completed 13 scenarios and all 212 assertions passed, recorded in verification/completed_tests.json. Independent parsing, native-export pin comparisons, footprint pad-number checks and static truth-table checks also passed.** The PDF is now an actual KiCad export. Simulation uses documented macromodels and representative discrete devices; no physical breadboard testing has been performed. See `Verification_Report.md` and `simulation/README.md` for the recorded results and model limits.

## 1. Circuit architecture

The magnetic contact closes electrically when the magnet is beside it, corresponding to a physically closed door. Without the magnet the contact is open. Buy a reed described as **NO without a magnet**, then install its magnet so that it closes with the door; confusing this convention with a door-alarm vendor's NC terminology is a common mistake. Verify with a continuity meter.

R1 pulls SENSE high; SW2, J2 and R2 pull it low with the door closed. C1 filters short contact disturbances. U3C has both inputs connected to GRACE_HIGH from U4 and produces RESET_N = NOT(GRACE_HIGH). U3A receives SENSE on pin 1 and RESET_N on pin 2, producing SAFE_OR_HELD = NOT(SENSE AND RESET_N). This signal is high when the door is closed, RESET is held, or its release grace is active. U3B inverts it after a short intentional assertion delay to produce SET_ALARM. A broken contact wire behaves like an open door outside the held/timed grace interval.

U1A uses its asynchronous SET and RESET inputs. SET_ALARM sets the latch. Closing the door merely releases SET; the stored alarm remains until the button is pressed. D and CLK are grounded because synchronous operation is unused. Q is ALARM_ACTIVE and /Q is NORMAL.

U4 is a second NE555 used for the RESET release grace. The same SW1 button now pulls BUTTON_N low, with R5 changed to a 10k pull-up. U4 TRIG is BUTTON_N. While held, D7/R19 keep C10 well below U4's threshold, so its output GRACE_HIGH remains high. On release, C10 charges through R18 and RV1; U4 returns low after the calibrated delay. Both U3C inputs receive GRACE_HIGH. U3D provides RESET_ACTIVE after the existing short assertion delay. SET is inhibited and the alarm latch is cleared throughout the held and timed interval. Normal openings outside this interval still trigger after only the original millisecond sensor/filter delay.

Hold RESET at least 0.1s before opening. Release it to start about 3.1s grace; if the door closes before expiry, no alarm is stored. If still open at expiry, the alarm latches. Another press and release clears the alarm and restarts grace. Every RESET release starts grace, including a release while the door is closed; an opening within that interval is also bypassed. Once grace ends with a closed door, subsequent openings are immediate.

Q1 and Q2 switch the red and green LEDs, respectively. This keeps LED current out of the CMOS outputs. U2 is an astable oscillator. Its output switches Q3, which switches the external active buzzer. The buzzer makes its own audio-frequency tone; U2 supplies the approximately 2Hz on/off envelope.

### Design choices for reliable implementation

1. A four-NAND implementation of the Boolean equations alone does not guarantee that asynchronous SET and RESET never overlap during propagation delays. R3/C2 and R6/C3 delay assertion; D2/R4 and D3/R7 provide faster release. Both delayed nodes feed **Schmitt inputs**, rather than applying slow RC edges directly to the CD4013. This adds deliberate dead time when changing between alarm SET and the held/timed RESET.
2. The bipolar NE555 RESET input can source as much as 1.5mA when low, according to its datasheet. A directly connected CD4013 output is an unattractive worst-case sink at the required low voltage. Q4 buffers NORMAL: when NORMAL is high, Q4 pulls TIMER_ENABLE low; when an alarm sets NORMAL low, R17 pulls TIMER_ENABLE high. This reproduces the Q polarity at the timer's RESET input while isolating the CMOS output from its reset current.
3. Startup is explicitly manual. Close the door, wait at least 0.1 seconds after applying power, and press RESET for at least 0.1 seconds, release, and allow the calibrated grace to end before testing an ordinary opening. A simple RC power-on reset was deliberately omitted because it can interact with SET and behave poorly on slow ramps or quick power cycling.

### Interlock timing and limits

Each slow path has 100k x 100nF = 10ms nominal time constant. A falling delayed node crosses the Schmitt lower threshold after several milliseconds. Its fast rising path charges through a diode and 1k resistor, plus the gate's output resistance. The diode's forward drop leaves the high node comfortably above the Schmitt rising threshold at the intended 9V input.

The independent timing calculation uses an assumed Schmitt threshold envelope of 0.2-0.7 times VDD, 1% resistors, 10% capacitors, a fast-path high target of at least 0.88 VDD, and effective fast-path resistance at most 6k. Under those assumptions, minimum assertion delay is 3.18ms and maximum release delay is 1.05ms, giving approximately 2.1ms dead time before propagation allowance. These are **conditional design calculations**, not guaranteed manufacturer timing limits at exactly 9V or a measured transient result. The current transient test results and measured dead times are recorded in Verification_Report.md. They depend on the macromodel assumptions; verify U1 pins 4 and 6 with a physical oscilloscope before fabrication.

Once settled, SET_ALARM = DOOR_OPEN_PHYSICAL AND NOT(GRACE_HIGH), and RESET_ACTIVE = GRACE_HIGH. The existing RC networks release the old asynchronous command before asserting the new one under the stated timing assumptions. Green indicates a cleared alarm latch during both held bypass and timed grace, rather than proving that the door is closed. Power ramps and brownouts remain unqualified and manual initialization is still required after every power interruption.

## 2. Exact IC connections

Pin numbers below are for the PDIP packages, viewed from above. Align pin 1 with the notch/dot and check orientation before power is applied.

### U1 - TI CD4013BE, DIP-14

| Pin | Function | Connection |
|---|---|---|
| 1 | Q1 | ALARM_ACTIVE -> R8 -> Q1 base |
| 2 | /Q1 | NORMAL -> R15 -> Q2 base; R16 -> Q4 base |
| 3 | CLOCK1 | GND |
| 4 | RESET1, active high | RESET_ACTIVE, U3 pin 11 |
| 5 | D1 | GND |
| 6 | SET1, active high | SET_ALARM, U3 pin 4 |
| 7 | VSS | GND |
| 8 | SET2 | GND |
| 9 | D2 | GND |
| 10 | RESET2 | +9V, holding unused channel reset |
| 11 | CLOCK2 | GND |
| 12 | /Q2 | Explicit no-connect |
| 13 | Q2 | Explicit no-connect |
| 14 | VDD | +9V; C7 100nF to GND |

### U3 - TI CD4093BE, DIP-14

| Gate / supply | Input pins | Output pin | Function |
|---|---|---|---|
| U3A | 1 = SENSE; 2 = RESET_N | 3 = SAFE_OR_HELD | Door sensing with held-button inhibit |
| U3B | 5, 6 = SET_RC | 4 = SET_ALARM | Delayed SET assertion, rapid release |
| U3C | 8, 9 = GRACE_HIGH | 10 = RESET_N | Invert held/timed bypass; inhibit SET |
| U3D | 12, 13 = RESET_RC | 11 = RESET_ACTIVE | Delayed RESET assertion, rapid release |
| Supply | 14 = +9V; 7 = GND | - | C9 100nF across supply |

The official KiCad `4xxx:HEF4093B` symbol has the same functional pinout and is used with **CD4093BE value, TI datasheet, and DIP-14 footprint overrides**. It is not an instruction to buy an SOIC part. All four gates are used.

### U2 - TI NE555P, DIP-8

| Pin | Function | Connection |
|---|---|---|
| 1 | GND | GND |
| 2 | TRIG | TIMING, also pin 6 and C4 positive |
| 3 | OUT | BUZZER_DRIVE -> R11 -> Q3 base |
| 4 | RESET, active low | TIMER_ENABLE: Q4 collector and R17 bottom |
| 5 | CONT | C5 10nF to GND |
| 6 | THRES | TIMING, also pin 2 |
| 7 | DISCH | R9/R10 junction |
| 8 | VCC | +9V; C8 100nF to GND |

### U4 - TI NE555P, DIP-8, release-grace timer

| Pin | Function | Connection |
|---|---|---|
| 1 | GND | GND |
| 2 | TRIG | BUTTON_N; SW1 to GND and R5 10k pull-up |
| 3 | OUT | GRACE_HIGH -> U3 pins 8 and 9 |
| 4 | RESET, active low | +9V |
| 5 | CONT | C12 10nF to GND |
| 6 | THRES | GRACE_RC; C10 positive, RV1 pins 2/3, D7 anode |
| 7 | DISCH | GRACE_RC, also pin 6 |
| 8 | VCC | +9V; C11 100nF to GND |

R18 220k goes from +9V to RV1 pin 1. RV1 is a 200k Bourns 3296W-1-204LF trimmer; tie wiper pin 2 to pin 3 and connect both to GRACE_RC. D7 anode is GRACE_RC, its cathode is GRACE_DISCH; R19 1k goes from GRACE_DISCH to BUTTON_N. This limits the C10 discharge current into SW1 and clamps the timing node low while RESET is held. C10 is 10uF/16V, positive at GRACE_RC. Check purchased trimmer pin positions against the included official KiCad 9.0.7 footprint and Bourns drawing.

`ALARM_ACTIVE` is a CMOS logic signal. `BUZZER_DRIVE` is the NE555 output before R11, not the buzzer's switched negative terminal. `BUZZER_LOW` is Q3 collector and J3 pin 2.

## 3. Other component connections and ratings

The CSV pin netlist in `verification/pin_netlist.csv` gives every component's electrical connections, including the external devices. Revision 1.4 shows every signal as a continuous wire. Labels identify these drawn conductors; solid dots join wires, and crossings without dots remain separate. Revision 1.4 changes two U3 input connections for the held bypass; its current topology is covered by the new simulation results.

- **Sensor:** R1 100k from +9V to SENSE; R2 1k from SENSE to REED_WIRE; C1 100nF from SENSE to GND. J2 pin 1 is REED_WIRE and pin 2 is GND. SW2 connects these two nets when the magnet is present. Closed-door DC SENSE is approximately 0.086V at an 8.7V rail. Opening charge time constant is 10ms; closing is approximately (100k parallel 1k) x 100nF = 99us. R2 limits capacitor discharge into the reed.
- **SET delay:** R3 100k from SAFE_OR_HELD to SET_RC; C2 100nF from SET_RC to GND. D2 anode is SAFE_OR_HELD, cathode is SET_FAST; R4 1k joins SET_FAST to SET_RC.
- **RESET / grace:** R5 10k from +9V to BUTTON_N; SW1 from BUTTON_N to GND. U4 output GRACE_HIGH feeds U3C. R6 100k from RESET_N to RESET_RC; C3 100nF to GND. D3 anode is RESET_N, cathode is RESET_FAST; R7 1k joins RESET_FAST to RESET_RC.
- **LEDs:** +9V -> R13/R14 3.3k -> red/green LED anode; LED cathode -> Q1/Q2 collector. Emitters to GND. R8/R15 22k connect ALARM_ACTIVE/NORMAL to their respective bases. Expected LED current is approximately (8.7 - 2.0 - 0.2)/3300 = 1.97mA. Use efficient LEDs; green forward voltage can differ.
- **Timer reset buffer:** NORMAL -> R16 22k -> Q4 base; emitter to GND; collector to TIMER_ENABLE; R17 10k from +9V to TIMER_ENABLE. At a nominal 8.7V rail, even 0.4mA high RESET input current leaves approximately 4.7V, well above its maximum 1V reset threshold. When low, Q4 sinks at most roughly 0.9mA through R17 plus 1.5mA from U2; its base drive is about 0.3mA. Check low voltage below 0.3V on the breadboard.
- **Buzzer driver:** BUZZER_DRIVE -> R11 1k -> Q3 base; R12 100k from base to GND. Q3 emitter to GND, collector to BUZZER_LOW. J3 pin 1 = +9V, pin 2 = BUZZER_LOW. At a conservative 6V NE555 high level, base current is approximately (6 - 0.9)/1000 = 5.1mA. A 30mA load is a forced gain of about 6; the example 7mA buzzer has considerably more margin. Confirm Q3 saturation with the actual buzzer. Do not substitute a high-current siren.
- **Buzzer selection:** Use a continuous-tone, internally driven DC active buzzer rated nominally 9V and explicitly able to operate at about 8.5V; current must not exceed 30mA. A documented wired example is Ariose **LF-PB24W34A-001**, operating 3-30V, maximum 7mA at 9V, continuous tone. Its exact retail price was not verified. The BOM's NT$42 is a generic wired-buzzer allowance, not a quotation for the Ariose part. Confirm the actual purchased buzzer's voltage/current specification.
- **Flyback:** D4 1N5819 Schottky anode to BUZZER_LOW and cathode/banded end to +9V. It is included to accommodate an inductive active buzzer substitution; the specified piezo example does not need an inductive flyback clamp.
- **Power:** J1 pin 1 = input +9V, pin 2 = GND. D1 1N5819 anode to VIN and cathode/banded end to protected +9V. The protected rail's name is +9V although the diode reduces it by a few tenths of a volt. C6 100uF/16V across protected supply. C7/C8/C9 100nF each directly at U1/U2/U3 supply pins. C4 and C6 positive leads go to their named positive nets; negatives go to GND.

Use 1% 0.25W axial resistors. Use +/-10% stable 100nF capacitors for C1-C3, not poorly specified high-loss ceramics. Capacitors should be rated at least 16V, preferably 25-50V for ceramics. The footprint library contains standard through-hole sizes; lead-form or buy components matching their pitches. For the specified onsemi 2N3904, pin 1 = emitter, 2 = base, 3 = collector. Other transistor types, especially BC547, can have a different lead order.

## 4. Oscillator calculations

For RA = R9 = 10k, RB = R10 = 33k, C = C4 = 10uF:

```
tHIGH = ln(2) (RA + RB) C = 0.29805 s
tLOW  = ln(2) RB C        = 0.22874 s
T     = 0.52679 s
f     = 1 / T            = 1.89828 Hz
Duty  = (RA + RB) / (RA + 2 RB) = 56.58%
```

With 1% resistors and a +/-20% electrolytic, the ideal tolerance range is approximately 1.57-2.40Hz before timer threshold, leakage and temperature errors. The completed nominal transient simulation produced the nominal frequency/duty recorded in Verification_Report.md; the selected slow/fast component and supply cases produced 1.5731Hz and 2.4059Hz. This is an approximately 2Hz indicator, not a precision clock. The first high pulse after enabling can be longer because C4 starts below the normal 1/3 VCC trigger point. U2 RESET forces its output low when cleared, so Q3 and the buzzer are off.

TI specifies 3-18V operation for both CMOS parts and 4.5-16V for NE555. The nominal protected 9V system is compatible. The CMOS outputs that feed CMOS inputs have little static loading. The LED and Q4 base resistors limit the loaded NORMAL output to roughly 0.7mA at this rail; verify its high voltage with the actual ICs at room temperature. Never use 74HC logic as a 9V substitute. Use a regulated 9V source for repeatable tests; this circuit does not include a battery monitor or undervoltage lockout.

## 5. Behavior and delay calibration

| Door / action | Alarm result |
|---|---|
| Ordinary opening after all grace has expired | Alarm latches immediately after the millisecond filter |
| Close after an alarm, without RESET | Alarm continues |
| Hold RESET, door open or closed | Latch clears; green on, red/buzzer off |
| Release RESET with door open | Quiet for the calibrated >3s interval; alarm if still open at expiry |
| Close before grace expires | No intrusion is stored; stays quiet |
| Press RESET again during grace | C10 discharges; next release restarts the full interval |
| Open after grace ends with a closed door | Immediate alarm |

The timer charges from the diode-clamped starting voltage V0, so the release delay is approximately:

```
t = (R18 + RV1_effective) * C10 * ln[(VDD - V0) / (VDD - VTH)]
VTH approximately 2/3 VDD; V0 approximately 0.3-0.6V after holding RESET.
```

With R18 = 220k and RV1 effective resistance about 80k, C10 = 10uF, the expected delay is a little over 3s. The exact completed measurements are in Verification_Report.md. The usual 1.1RC expression assumes a zero initial capacitor voltage; the hold-discharge diode makes that an approximation here. Electrolytic tolerance, leakage, timer thresholds, temperature and hold duration affect the result. **Calibrate the measured RESET-release-to-alarm interval to about 3.1s on the actual breadboard. Uncalibrated parts do not guarantee an exact 3s interval.** The simulation's slow/fast C10 cases use different RV1 settings to represent this physical calibration, rather than claiming one trimmer position is exact across all components.

## 6. Physical breadboard test procedure - not yet performed

1. Disconnect power and check IC orientation, transistor E-B-C order, diode/LED/electrolytic polarity and supply shorts. U4 has its own C11 100nF at pins 8/1 and C12 10nF at pin 5. Check the four-leg button's actual switching pairs with a meter.
2. SW1 must now switch BUTTON_N to GND. R5 is 10k to +9V. Do not retain the old active-high SW1 wiring. U3 pins 8 and 9 receive U4 pin 3, rather than the raw button.
3. With power off, begin with about 80k between RV1 pin 1 and the tied pins 2/3. Leave the buzzer disconnected initially. Apply a current-limited regulated 9V supply, initially about 40mA limit with no buzzer.
4. Close the door, wait for a stable supply, hold RESET for at least 0.1s, then release. Check green on, red off, U1 Q low and U2 RESET pin below 0.3V. Allow about 4s before testing an ordinary opening.
5. Open without pressing RESET: alarm must latch promptly. Close without RESET: alarm must continue. Check the buzzer oscillator near 1.9Hz and its timing node cycling between approximately 1/3 and 2/3 supply after the initial pulse.
6. Keep the door open, hold RESET for at least 0.5s, then release and measure time to the red LED/alarm. Adjust RV1 to about 3.1s. Increasing effective resistance increases delay. Repeat several times with both 0.1s and longer holds, confirming no alarm before 3s under the intended conditions. Recalibrate when changing C10 or timer IC, or if the supply/temperature range changes materially.
7. Hold RESET and open the door: no alarm. Release and close within 3s: no alarm at expiry. Open again after grace expires: prompt alarm. Repeat but leave the door open: alarm after grace. Press/release again during grace: a fresh full interval should start.
8. Scope U1 pin 6 SET and pin 4 RESET together during button/grace transitions with the door open. Confirm a both-low dead time and no both-high interval. Check U4 pin 3 is a valid high into U3 pins 8/9 during grace. Verify actual RC interlock behavior and contact bounce.
9. Disconnect power, connect the <=30mA active buzzer with J3 polarity correct, and increase supply current limit as needed (for example 100mA). Repeat all behavior tests. Check Q3's settled on voltage below about 0.3V and measure actual buzzer current. Confirm no resets from buzzer supply spikes.
10. Test power cycling, slow ramps, battery decline and real contact/cable disturbances separately. Reinitialize manually after interruptions; startup and brownout behavior have not been qualified. Record hardware measurements before PCB fabrication.

## 7. BOM and budget

The BOM includes required quantities and **twice each quantity for an equal spare set**. Estimated totals are **NT$237.50 for one set and NT$475.00 for two sets**, leaving NT$25 below the NT$500 component/material ceiling. The estimate includes magnets, sockets, budget batteries/snaps, cable mates, hookup wire and a small perfboard allowance. It excludes buying a breadboard, tools, shipping and commercial PCB fabrication. RV1 uses the checked 100Y listing at NT$52 per two-piece pack; most other prices remain engineering allowances. All prices must be confirmed locally before buying; the exact qualified buzzer example is not price-verified. The budget is an estimate, not proof of an available delivered kit price. No purchases were made.

## 8. Opening, verification, and later PCB work

Keep the whole project folder together. Open `Door_Security_Alarm.kicad_pro` in KiCad 9 or later, then the schematic. Embedded symbols support viewing even without globally installed libraries; `sym-lib-table` and `fp-lib-table` resolve the supplied project libraries for editing and PCB transfer. Review the symbol and footprint associations before Update PCB from Schematic. SW2 and BZ1 are intentionally excluded from the board; their connectors J2/J3 are included.

The actual KiCad ERC and PDF export were completed. To repeat these checks with KiCad installed:

```sh
kicad-cli sch erc --output verification/KiCad_ERC.rpt Door_Security_Alarm.kicad_sch
kicad-cli sch export pdf --output Door_Security_Alarm_KiCad_export.pdf Door_Security_Alarm.kicad_sch
```

Equivalent commands were executed with the temporary KiCad 9.0.7 CLI. The delivered PDF is `Door_Security_Alarm.pdf`; the command above writes a separate export when repeating the check. On macOS the CLI normally lives inside `/Applications/KiCad/KiCad.app/Contents/MacOS/`.

The independent verifier reads the saved schematic rather than trusting only the generator's internal connection map. It checks all 150 placed pin occurrences, all 35 named nets, expected manufacturer pin assignments, no unintended label shorts, explicit no-connects, basic output conflicts, complete IC unit placement, and pad-number availability in all 51 board-mounted component footprints. It also cross-checks the native KiCad export with zero pin/value/footprint discrepancies. The independent parser does not replace the actual KiCad ERC, which has now passed. Physical footprint measurements remain pending. See `Verification_Report.md` and `verification/verification_results.json`.

When designing the PCB later, put C7/C9 close to CMOS power pins, C8 next to U2, and C11 next to U4. Keep C10/R18/RV1/D7/R19 and C12 near U4, away from the buzzer switching loop. Keep the buzzer current loop near J1/C6/Q3/J3 and return it separately from the sensor ground. Place D4 near J3/Q3, keep C4/R9/R10 close to the timer, and mark all connector polarities and IC notches. Check actual switch dimensions, capacitor diameters/pitches, and transistor lead order against purchased parts.

## 9. Sources

Manufacturer data used for pin and electrical review:

- [TI CD4013B datasheet](https://www.ti.com/lit/ds/symlink/cd4013b.pdf), pin table p.3; asynchronous functions and operating conditions.
- [TI CD4093B datasheet](https://www.ti.com/lit/ds/symlink/cd4093b.pdf), functional diagram, supply limits and Schmitt behavior.
- [TI NE555 datasheet](https://www.ti.com/lit/ds/symlink/ne555.pdf), pin table p.3, RESET thresholds/currents p.5, astable operation.
- [onsemi 2N3903/2N3904 datasheet](https://www.onsemi.com/pdf/datasheet/2n3903-d.pdf), E/B/C numbering and transistor ratings.
- [Ariose internal-drive buzzer specifications](https://www.ario.com.tw/en/product-c70455/Piezoelectric-Buzzer-Internal-Drive.html), LF-PB24W34A-001, 3-30V and maximum 7mA at 9V.
- [Bourns 3296 manufacturer drawing](https://www.bourns.com/docs/product-datasheets/3296.pdf), wiper pin 2 and W through-hole package.
- [100Y RV1 price listing](https://www.100y.com.tw/product/14992), NT$52 per 2 pieces, checked 15 October 2026.
- [Official KiCad 9 symbol library](https://gitlab.com/kicad/libraries/kicad-symbols/-/tree/9.0.0) and [footprint library](https://gitlab.com/kicad/libraries/kicad-footprints/-/tree/9.0.0).

Manufacturer PDFs are saved under `vendor/datasheets`. Price references are in the BOM. Supplier price allowances are distinct from manufacturer electrical specifications.


## 10. Completed software test evidence

The authoritative completed scenario/check counts and per-case settings are in `verification/completed_tests.json`, `simulation/results/simulation_summary.json` and `Verification_Report.md`. Cases separately assert prompt ordinary opening, held bypass, >3s release delay, close-before-expiry cancellation, restart on RESET, initial states, bounce and selected calibrated component/supply corners. Each result records the native electrical netlist hash. The buzzer load is a DC envelope, not an acoustic model. Physical testing above remains necessary.

## 11. Changes from revision 1.3

Add U4 NE555P, R18 220k, R19 1k, RV1 200k trimmer, C10 10uF/16V, C11 100nF, C12 10nF, D7 1N4148 and one DIP-8 socket. Change R5 from a 100k pull-down to a 10k pull-up. Move the supply-side SW1 contact from +9V to GND; its other contact is BUTTON_N. Connect U3 pins 8 and 9 to U4 pin 3 (GRACE_HIGH). U3 pin 2 stays on RESET_N. The rest of the latch, sensor, astable and buzzer driver remain as before. This revision has 53 physical schematic components; no PCB layout was created.
