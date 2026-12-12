# Door Security Alarm · 門磁警報器

A 9 V door alarm built from discrete logic, with no microcontroller and no firmware. It includes a KiCad schematic, SPICE verification, a step-by-step 3D **perfboard build guide** and an interactive **circuit animation** that explains how every part works.

用分立邏輯 IC 做成的 9 V 門磁警報器，不用微控制器，也沒有韌體。專案包含 KiCad 電路圖、SPICE 驗證、一步一步的 3D **洞洞板組裝指南**，以及一個說明每個零件作用的互動式**電路原理動畫**。

[English](#english) · [繁體中文](#繁體中文)

| Perfboard build guide · 洞洞板組裝指南 | Circuit lab · 電路原理動畫 |
|---|---|
| ![3D perfboard build guide](docs/images/build_guide.jpg) | ![Interactive circuit animation](docs/images/circuit_lab.jpg) |

---

## English

### What it does

| Action | Result |
|---|---|
| Door opens while armed | Alarm immediately: red LED and beeping buzzer |
| Door closed again | The alarm **keeps going** (it is latched) until RESET |
| Hold RESET, then open the door | Silent bypass for as long as RESET is held (green LED) |
| Release RESET | About **3 s grace**; close the door within it and nothing happens |
| Grace ends with the door still open | Alarm |

### Circuit at a glance (revision 1.4)

- **Sensor:** Y213 reed switch (closed by the door magnet) with an RC filter.
- **Logic:** CD4093 quad Schmitt NAND for sensing, the set/reset interlock and the RESET handling.
- **Alarm memory:** CD4013 flip-flop used as a set/reset latch.
- **Grace timer:** NE555 **monostable** (U4). RV1 is a 200 kΩ trimmer, calibrated to about 80 kΩ for roughly 3.1 s.
- **Beeper:** NE555 **astable** (U2), about 1.9 Hz (0.30 s on, 0.23 s off). It is enabled through Q4.
- **Drivers:** four 2N3904 transistors for the red LED, the green LED, the buzzer and U2's enable.
- **Buzzer:** active buzzer (OBO-35C1, about 2.8 kHz tone).
- **Power:** 9 V battery through a 1N5819 reverse-protection diode.

### Quick start

Both web pages run fully offline. Double-click the HTML file to open it, or serve the folder locally.

- **Build guide:** `Board_Wiring/ELVIS/Door_Alarm_ELVIS_3D.html`. 239 steps on a 52 × 34 double-sided perfboard. It is bilingual and includes a multimeter check for every stage, with probe holes. Add `?bb=1` to the URL to show the breadboard version.
- **Circuit lab:** `Board_Wiring/ELVIS/circuit_lab/index.html`. A live simulation with a schematic and perfboard view, a scope, a guided tour, scenarios and slow motion down to 1/1000.
- **On macOS:** double-click `Start Door Alarm Guide.command`. It serves the guide on your Wi-Fi so you can follow it on an iPhone or iPad.

```sh
cd Board_Wiring/ELVIS && python3 -m http.server 8000
# http://localhost:8000/Door_Alarm_ELVIS_3D.html
# http://localhost:8000/circuit_lab/
```

### Repository layout

| Path | Contents |
|---|---|
| `Door_Security_Alarm.kicad_pro` / `.kicad_sch` / `.pdf` | KiCad 9 schematic and its PDF export |
| `Door_Security_Alarm_Voltage_Current.*` | Same schematic annotated with expected voltages and currents |
| `DoorAlarm.kicad_sym`, `vendor/` | Project symbol subset and the official KiCad footprints it uses |
| `Door_Security_Alarm_BOM.csv`, `Full_Component_List.md` | Bill of materials (NT$ estimates) |
| `Circuit_Explanation.md` | Architecture, IC pin tables, design decisions, datasheet links |
| `Circuit_Operation_zh_TW.md`, `Bench_Test_Guide_zh_TW.md` | Operation, calibration and bench tests (Traditional Chinese) |
| `Verification_Report.md`, `verification/` | ERC report, netlist, test records |
| `simulation/` | ngspice decks, models, logs, summaries and plots |
| `scripts/` | Generate the schematic, verify it, run the simulations |
| `Board_Wiring/Perfboard_Optimized.json` | Final perfboard layout (parts, jumpers, solder bridges) |
| `Board_Wiring/ELVIS/` | Build guide generator, the generated guide, and `circuit_lab/` |

### Rebuild and test

```sh
# Build guide + circuit-lab board data (Python 3)
python3 Board_Wiring/ELVIS/build_elvis.py

# Circuit lab checks (Node.js 18+)
node Board_Wiring/ELVIS/circuit_lab/tests/check_netlist.mjs   # drawing == KiCad netlist
node Board_Wiring/ELVIS/circuit_lab/tests/check_sim.mjs       # simulation behaviour

# Schematic electrical rules check (KiCad 9 CLI)
kicad-cli sch erc --exit-code-violations Door_Security_Alarm.kicad_sch
```

The records in `verification/` and `simulation/` were made for revision 1.4 on 2026-10-15. A later edit left SW1's footprint field empty; its datasheet link points to the tact switch actually used. As a result, `scripts/verify_design.py` now stops with "Missing footprint SW1". The connectivity is unchanged: the generated pin list matches the recorded one.

`Board_Wiring/Perfboard_Optimized.json` contains small hand edits that match the board as it was actually soldered. `place_neat.py` and `route_neat.py` show how the original layout was generated. They write to separate files and do not overwrite it.

### SPICE simulation

You need ngspice 47 with XSPICE, plus Python 3 with NumPy (and Matplotlib for plots). The CD4093B model belongs to Texas Instruments and is **not included**:

1. Download TI's [SCHM024](https://www.ti.com/lit/zip/SCHM024) and put `CD4093B.lib` in `simulation/models/`.
2. Run the following:

```sh
python3 scripts/adapt_ti_model.py
python3 scripts/simulate_design.py --ngspice /path/to/ngspice
python3 scripts/summarize_tests.py
```

Raw waveform data (about 1 GB) is not stored; it is regenerated by the run. Model choices and their limits are described in `simulation/README.md`.

### Status and limits

- Recorded for revision 1.4: KiCad ERC 0 errors and 0 warnings; all 13 ngspice scenarios with 212 assertions passed (`verification/completed_tests.json`).
- The perfboard layout matches a board that was actually soldered.
- This is a hobby and learning project, not a certified security product. Calibrate RV1 on your own board.

### License

The project's own files are under the [MIT License](LICENSE). Third-party material:

- `vendor/` (KiCad symbols and footprints): CC BY-SA 4.0. See the license files in that folder.
- `Board_Wiring/ELVIS/vendor/` (three.js, OrbitControls): MIT, © three.js authors.
- Manufacturer datasheets and the TI SPICE model are not redistributed. Links are in `Circuit_Explanation.md`.

---

## 繁體中文

### 功能

| 操作 | 結果 |
|---|---|
| 監控中開門 | 立即警報：紅燈亮、蜂鳴器嗶嗶響 |
| 再把門關上 | 警報**持續**（有記憶），要按 RESET 才解除 |
| 先按住 RESET 再開門 | 按住期間安靜旁路（綠燈） |
| 放開 RESET | 約 **3 秒緩衝**，期間關好門就不會響 |
| 緩衝結束門還開著 | 警報 |

### 電路重點（1.4 版）

- **感測：** Y213 磁簧開關（門上磁鐵靠近時接通），加 RC 濾波。
- **邏輯：** CD4093 四組施密特 NAND，負責感測、設定／重置互鎖、RESET 處理。
- **警報記憶：** CD4013 正反器當作 SR 栓鎖。
- **緩衝計時：** NE555 **單穩態**（U4）。RV1 是 200 kΩ 微調電阻，調到約 80 kΩ，約 3.1 秒。
- **嗶聲節奏：** NE555 **無穩態**（U2），約 1.9 Hz（響 0.30 s、停 0.23 s），由 Q4 控制開關。
- **驅動：** 四顆 2N3904，分別驅動紅燈、綠燈、蜂鳴器和 U2 的致能。
- **蜂鳴器：** 有源蜂鳴器（OBO-35C1，音調約 2.8 kHz）。
- **電源：** 9 V 電池經 1N5819 防反接二極體。

### 快速開始

兩個網頁都可以完全離線使用，直接雙擊 HTML 檔就能開，也可以用本機伺服器開。

- **組裝指南：** `Board_Wiring/ELVIS/Door_Alarm_ELVIS_3D.html`。52 × 34 雙面洞洞板，共 239 步，中英雙語，每個階段都有三用電表檢查（標明紅、黑棒插哪個洞）。網址加 `?bb=1` 可顯示麵包板版本。
- **電路原理動畫：** `Board_Wiring/ELVIS/circuit_lab/index.html`。即時模擬，有電路圖和洞洞板視圖、示波器、導覽、情境示範，可慢動作到 1/1000。
- **macOS：** 雙擊 `Start Door Alarm Guide.command`，會在 Wi-Fi 上開伺服器，iPhone、iPad 也能跟著看。

### 重新建置與測試

請見上方英文段落的 [Rebuild and test](#rebuild-and-test)，指令相同。`Board_Wiring/Perfboard_Optimized.json` 含有配合實際焊接結果的手動修改。`place_neat.py`、`route_neat.py` 是原始排版的產生工具，它們輸出到另外的檔案，不會覆蓋這個檔案。

### SPICE 模擬

需要 ngspice 47（含 XSPICE）、Python 3 和 NumPy。TI 的 CD4093B 模型**沒有附在這裡**：

1. 請先到 [SCHM024](https://www.ti.com/lit/zip/SCHM024) 下載，把 `CD4093B.lib` 放進 `simulation/models/`。
2. 執行 `scripts/adapt_ti_model.py`，再執行 `scripts/simulate_design.py`。

原始波形資料約 1 GB，沒有上傳，執行模擬就會重新產生。

### 狀態與限制

- 1.4 版的紀錄：KiCad ERC 0 錯誤、0 警告；13 個 ngspice 情境、212 項斷言全部通過。
- 洞洞板排版與實際焊好的板子一致。
- 後來的修改讓 SW1 的封裝欄是空的（datasheet 連結指向實際使用的按鍵），所以 `scripts/verify_design.py` 會停在「Missing footprint SW1」，但電路連線沒有改變。
- 這是興趣與學習用的專案，不是認證的保全產品。RV1 請在自己的板子上校準。

### 授權

本專案自己的檔案採用 [MIT 授權](LICENSE)。第三方內容：

- `vendor/` 的 KiCad 符號與封裝：CC BY-SA 4.0。
- three.js：MIT。
- 原廠 datasheet 與 TI SPICE 模型沒有轉載，連結在 `Circuit_Explanation.md`。
