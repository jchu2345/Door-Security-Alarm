# Current component options — supplemental simulation (2026-10-16)

The run reads revision 1.4 KiCad XML connectivity without altering the released schematic. Intended substitutions: Y213 normally-open reed contact, Toshiba TC4093BP DIP14, and OBO-35C1 active 9V continuous-tone buzzer.

## Models and assumptions

- **Y213:** 10-ohm closed / 1e12-ohm open functional contact model. Repeated open/closed events model contact bounce. Magnetic distance and mechanical behavior are not modeled.
- **TC4093BP:** `TC4093_functional.lib` is **project-authored, not a Toshiba vendor model**. Separate smoothed threshold comparators and event-driven latch memory implement each Schmitt input. Positive/negative thresholds interpolate Toshiba's 5/10/15V typical values (2.8/5.3/7.8V and 2.3/4.5/6.6V). NAND output uses assumed 50ns set/reset delays, 20ns DAC transitions and a 10ns output RC pole and finite output resistance; the runner adds 300 ohms nominal output resistance, 5k in the selected weak-output stress scenario. Input capacitance is assumed 5pF. IC power consumption is not accurately represented. This model checks logic, timing interaction and selected drive margins, not Toshiba process/temperature corners or exact switching waveforms. The supply is settled, and threshold interpolation is intended only for 5–15V.
- **OBO-35C1:** 300-ohm equivalent load, representing 30mA at 9V. Actual simulated current varies with the protected supply voltage. Product current and minimum operating voltage remain unconfirmed. This is an electrical drive check; its acoustic oscillator, sound pressure and inrush are not simulated.
- Other devices use the revision 1.4 project functional/representative models. Slow/fast RC scenarios use separately recalibrated trimmer positions. Actual hardware must be calibrated to about 3.1 seconds.

## Reproduce

From the project root with Python/NumPy and ngspice 47 with XSPICE:

```sh
python3 simulation/current_options/check_thresholds.py
python3 simulation/current_options/run_options.py --ngspice /path/to/ngspice
python3 simulation/current_options/summarize_options.py
```

`check_thresholds.py` separately verifies six slow-ramp switching points at 8.5/9/9.5V against the expected interpolated thresholds with a ±0.05V tolerance. This verifies the implementation of the assumed thresholds; it does not qualify actual silicon.

The runner records the hash of the released native netlist (which remains labeled CD4093BE), plus the hash of the supplemental functional model. It does not claim a new exported native TC4093 schematic. Exact decks, logs, waveforms and per-case assertions are retained under `results/`; generated plots show recorded data. The main revision 1.4 verification report remains separate.

## Excluded exploratory attempts

The first proxy retained the adapted TI CD4093 framework with Toshiba threshold tables. Eight initial cases, then twelve in the parallel remaining set, passed, but the long random test aborted with a timestep error under trapezoidal integration and timed out under Gear / 100us. The first Gear required-sequence attempt also aborted. These preliminary outputs and the old proxy are not part of this repository. TABLE endpoint smoothing produced offsets around 0.063V at 5/15V during exploratory threshold checks. An intermediate native-switch model also aborted on a transition (not part of this repository). The final event-driven memory model avoids both that switch discontinuity and the algebraic comparator feedback. All final cases must be freshly simulated under its model hash; earlier passes are not reused.

Sources:
- Toshiba: https://toshiba.semicon-storage.com/info/TC4093BP_datasheet_en_20140301.pdf?did=19435&prodName=TC4093BP
- Buzzer: https://www.ltc.com.tw/products/or40635c1
- Y213 type: https://www.icshop.com.tw/products/368011000754

The event-memory model initially used zero for every Schmitt input memory in the explicitly selected `uic` cases. This caused a transient RESET pulse that incorrectly cleared the requested initial alarm state. The final runner initializes each Schmitt memory consistently with the capacitor/node initial conditions already selected for those cases. This corrects the settled-state test setup; it does not predict physical startup or add a power-on reset circuit. The earlier run is excluded from final counts (not part of this repository). Final result hashes must match the corrected model.
