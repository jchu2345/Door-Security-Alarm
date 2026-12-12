# Reproducible circuit simulation

Simulator: **ngspice 47**, built from the official stable source archive, with XSPICE enabled. The software tests use the component values and pin connectivity exported by **KiCad 9.0.7** into `verification/KiCad_netlist.xml`. They are not merely a truth-table calculation.

Install ngspice with XSPICE and Python 3 with NumPy. From the project root:

```sh
python3 scripts/simulate_design.py --ngspice /path/to/ngspice
```

The script puts the supplied `.spiceinit` beside the decks so PSpice compatibility mode is selected, runs each test to completion, and asserts its output conditions. It rejects aborted or incomplete transient runs even if ngspice exits with status zero. Test logs, decks, raw waveforms and machine-readable results are in `results/`.

To regenerate the plots, also install Matplotlib:

```sh
python3 scripts/plot_simulation.py
```

## Models and limits

- **CD4093B:** TI's official SCHM024 model, from https://www.ti.com/lit/zip/SCHM024. TI's model is not redistributed here: download SCHM024, put `CD4093B.lib` in `simulation/models/`, then run `python3 scripts/adapt_ti_model.py` to create `CD4093B_ngspice.lib`; `summarize_tests.py` checks that its SHA-256 matches the one recorded in every result. TI describes this as a typical behavioral model at 25C, not a full manufacturing-corner model.
- **ngspice adaptation:** `CD4093B_ngspice.lib` replaces discontinuous SGN functions with `tanh(x/0.001)`, removes four input dynamic-supply-current generators, and adds a 10ns internal feedback pole. Revision 1.4 also removes two unloaded diagnostic sign-source outputs after the dynamic-current sources are removed; these nodes have no remaining downstream use. Their removal preserves the external logic function but did not by itself resolve every Gear convergence failure. The completed long randomized case uses trapezoidal integration with a 0.5ms maximum step; the other cases use Gear. Both retain 1e-4 relative tolerance. These changes resolve numerical convergence failures on switch transitions. They retain the gate's Schmitt threshold tables, NAND function and output behavior, but mean this is an adapted vendor model. Run `scripts/adapt_ti_model.py` to reproduce the adaptation. The initial incompatible runs were not counted as passes.
- **CD4093 output resistance:** an additional 300 ohms per gate is used in the nominal deck. The stress case raises this to 5k, to challenge the RC interlock with weak gate charging; this is a chosen stress envelope, not a guaranteed datasheet corner specification.
- **CD4013:** the project-authored `FF4013` macromodel uses ngspice's D flip-flop with asynchronous SET/RESET, 170ns nominal delays, finite output resistance, and explicit possible startup states. It is not a manufacturer transistor-level model. ADC logic thresholds are fixed at 2.5/6.0V, appropriate only to the tested settled supply range.
- **NE555:** project-authored functional model with three 5k divider resistors, comparators, a state element, RESET override, discharge switch, finite output resistance and bipolar output headroom. Conservative RESET load terms transition smoothly between sourcing 1.5mA when low and drawing 0.4mA when high. This model checks operation and drive margins; it does not reproduce every internal bipolar transient or supply-current spike.
- **Transistors/diodes/LEDs:** representative SPICE models, documented in `functional_devices.lib`. BJT gain is reduced to 50 in the weak-driver case. These are not qualified vendor statistical models.
- **Contact model:** control sources vary over 1us; the conductance is finite, reaching a 10 ohm closed resistance and approximately 1e12 ohms open. This avoids ideal-switch numerical discontinuities. Real contact bounce is represented by repeated open/closed events.
- **Buzzer:** a DC resistance representing the external active buzzer's current envelope, normally 30mA at 9V. Its internal acoustic oscillator and sound pressure are not modeled.

Supply is already settled at each test's start. Tests of both logical initial alarm states do not constitute a supply-ramp or brownout qualification. The suite does not predict battery life, acoustic output, EMC, long sensor-cable immunity or the exact physical startup state. Measurements on a breadboard remain necessary before PCB fabrication.

LED, reset-buffer and buzzer-off voltage checks allow 1ms settling after a latch-output transition. The buzzer saturation check also allows 1ms after each oscillator rising output edge, then checks the maximum of every remaining on sample; adaptive samples at finite switching edges are not treated as settled saturation. They test the held state rather than treating a finite transistor switching interval as an instantaneous response.


## Revision 1.4 run set

All thirteen current scenarios completed and all 212 assertions passed. It separately checks prompt ordinary opening outside grace, held RESET, a calibrated delay greater than 3s after release, closing before expiry, pressing RESET to restart grace, contact bounce, initial states, selected weak-driver/RC/supply cases and 30 randomized actions. Exact completed counts are in results/simulation_summary.json and ../verification/completed_tests.json.

U4 uses the same functional NE555 model as U2. C10 is explicitly varied in the slow/fast cases; RV1 is set to 40k / 160k effective resistance to represent recalibration for those components. The nominal setting is 80k. These tests do not claim one physical trimmer position guarantees 3s across all part tolerances. Physical calibration to about 3.1s remains required.

Simulation temperature is 27C. Initially active cases explicitly initialize capacitors and skip the DC operating-point solve; this selects a settled initial condition rather than a power ramp. Failed numerical attempts were excluded from passing counts (their debug folders are not part of this repository). Final runs use the same current adapted model.

Raw waveform data (`.dat`, about 1 GB) are not stored in the repository; rerun the simulation to regenerate them. Decks, logs, summaries and plots are included. Each summary records electrical and model SHA-256 values; the report checks both, case settings, exact deck and completed log. `--reuse-passed` requires matching settings and both hashes. `--recheck-data` reruns assertions only when the exact deck and current model hash match. Single-case runs do not replace the aggregate summary.
