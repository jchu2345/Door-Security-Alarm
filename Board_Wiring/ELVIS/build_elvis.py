#!/usr/bin/env python3
"""Door Security Alarm (rev 1.4) build guide for the NI ELVIS II+.

Three physical layouts, each checked hole-by-hole against verification/KiCad_netlist.xml:
  compact   - one 63-column breadboard
  spacious  - two 63-column breadboards (A: logic, B: timers + outputs), more room per part
  perfboard - the project's 36 x 24 separate-hole perfboard (../Perfboard_Separate_Holes.json)
Every text is bilingual (English / Traditional Chinese). Writes elvis_layout.json and the
self-contained offline page Door_Alarm_ELVIS_3D.html (three.js inlined from ./vendor).
"""
import json, sys, xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
NETLIST = ROOT / "verification" / "KiCad_netlist.xml"
import os, re
PERF = Path(os.environ["PERF_JSON"]) if os.environ.get("PERF_JSON") else HERE.parent / "Perfboard_Optimized.json"   # neat rows: ../place_neat.py + ../route_neat.py
ONLY = os.environ.get("ONLY_PAGE")     # e.g. "Door_Alarm_ELVIS_3D_prev.html": write just this page (main design) and leave the others alone

def T(en, zh): return {"en": en, "zh": zh}

# Solid-core wire on hand: only BLACK, WHITE, RED and YELLOW. Every jumper gets one of those four:
# red = + supply (+9V, VIN, ELVIS SUPPLY+ / +5V), black = GND, yellow = zone link wires (zoned layout),
# other signals white (zoned layout, so the yellow links stand out) or yellow / white per net (other layouts).
WIRE_COLORS = ("black", "white", "red", "yellow")
COLOR_NAME = {"red": T("red", "紅"), "black": T("black", "黑"), "yellow": T("yellow", "黃"), "white": T("white", "白")}
def solid_color(net, layout_key, link=False, ref=""):
    if net in ("+9V", "VIN", "+5V"): return "red"
    if net == "GND": return "black"
    if link: return "yellow"
    if layout_key == "zoned": return "white"
    return ("yellow", "white")[sum(map(ord, net or ref)) % 2]

# ------------------------------------------------------------------ netlist
tree = ET.parse(NETLIST)
PIN_NET, VALUE = {}, {}
for c in tree.iter("comp"): VALUE[c.get("ref")] = c.findtext("value")
for n in tree.iter("net"):
    name = n.get("name").lstrip("/")
    if name.startswith("unconnected"): name = "NO_CONNECT"
    for nd in n.iter("node"):
        if not nd.get("ref").startswith("#"):
            PIN_NET[(nd.get("ref"), nd.get("pin"))] = name

# Hall-sensor add-on (zoned layout): not in the KiCad schematic yet, checked against this netlist instead.
MODULE_NET = {("U5", "1"): "+5V", ("C13", "1"): "+5V", ("R20", "1"): "+5V", ("R21", "1"): "+5V",
              ("U5", "2"): "GND", ("C13", "2"): "GND",
              ("U5", "3"): "HALL_OUT", ("R20", "2"): "HALL_OUT", ("Q5", "1"): "HALL_OUT",
              ("Q5", "2"): "HALL_BIAS", ("R21", "2"): "HALL_BIAS", ("Q5", "3"): "REED_WIRE"}
for k in ("C13", "R20", "R21"): VALUE.setdefault(k, {"C13": "100nF", "R20": "10k", "R21": "10k"}[k])

# ------------------------------------------------------------------ shared text
ROLE = {
 "D1": T("Reverse-polarity protection diode in the supply line.", "電源反接保護二極體。"),
 "C6": T("Bulk supply capacitor.", "電源儲能電容。"),
 "C11": T("Supply decoupling capacitor.", "電源去耦電容。"),
 "R1": T("SENSE pull-up: an open door pulls SENSE high.", "SENSE 上拉電阻：門打開時 SENSE 變為高電位。"),
 "R2": T("Series resistor between the reed switch and SENSE.", "磁簧開關與 SENSE 之間的串聯電阻。"),
 "C1": T("SENSE noise filter.", "SENSE 雜訊濾波電容。"),
 "SW2": T("Y213 reed switch (normally open, glass 2 × 14 mm): closed when the magnet is near (door closed). Not polarized. The glass is fragile: bend leads with pliers ≥ 3 mm from the glass.", "Y213 磁簧開關（常開、玻璃管 2 × 14 mm）：磁鐵靠近時導通（門關上）。沒有極性。玻璃易碎：用尖嘴鉗在離玻璃 3 mm 以上處彎腳。"),
 "U4": T("NE555 grace timer: RESET hold plus the ~3.1 s release delay.", "NE555 寬限計時器：按住 RESET 以及放開後約 3.1 秒的延時。"),
 "C12": T("U4 control-voltage filter.", "U4 控制電壓濾波電容。"),
 "R18": T("Grace timing resistor (fixed part).", "寬限時間電阻（固定部分）。"),
 "RV1": T("Grace timing trimmer. Pre-set pin 1 to pin 2 to about 80 kΩ, calibrate to 3.1 s later.", "寬限時間微調電阻。先把第 1 腳到第 2 腳調到約 80 kΩ，之後再校準到 3.1 秒。"),
 "C10": T("Grace timing capacitor.", "寬限時間電容。"),
 "D7": T("Discharges C10 while RESET is held.", "按住 RESET 時讓 C10 放電。"),
 "R5": T("RESET button pull-up.", "RESET 按鈕上拉電阻。"),
 "R19": T("Limits the C10 discharge current.", "限制 C10 放電電流。"),
 "SW1": T("RESET / bypass push button to GND. Use two diagonally opposite pins of the 4-pin switch.", "RESET／旁路按鈕，按下接地。四腳按鈕請用對角的兩支腳。"),
 "U3": T("CD4093 Schmitt NAND: door detect, filters and reset inverter.", "CD4093 施密特 NAND：開門偵測、濾波與重置反相。"),
 "C9": T("U3 decoupling capacitor.", "U3 去耦電容。"),
 "R6": T("Reset filter, slow path.", "重置濾波（慢速路徑）。"),
 "D3": T("Reset filter fast-release diode.", "重置濾波快速釋放二極體。"),
 "R7": T("Reset filter, fast path.", "重置濾波（快速路徑）。"),
 "C3": T("Reset filter capacitor.", "重置濾波電容。"),
 "R3": T("Door-open filter, slow path (~10 ms).", "開門濾波（慢速路徑，約 10 ms）。"),
 "D2": T("Door filter fast-clear diode.", "開門濾波快速清除二極體。"),
 "R4": T("Door filter, fast path.", "開門濾波（快速路徑）。"),
 "C2": T("Door filter capacitor.", "開門濾波電容。"),
 "U1": T("CD4013 latch: remembers the alarm.", "CD4013 鎖存器：記住警報狀態。"),
 "C7": T("U1 decoupling capacitor.", "U1 去耦電容。"),
 "Q1": T("Red LED driver transistor.", "紅色 LED 驅動電晶體。"),
 "R8": T("Q1 base resistor.", "Q1 基極電阻。"),
 "D5": T("Red ALARM LED.", "紅色警報 LED。"),
 "R13": T("Red LED current limit (~2 mA).", "紅色 LED 限流電阻（約 2 mA）。"),
 "Q2": T("Green LED driver transistor.", "綠色 LED 驅動電晶體。"),
 "R15": T("Q2 base resistor.", "Q2 基極電阻。"),
 "D6": T("Green NORMAL LED.", "綠色正常 LED。"),
 "R14": T("Green LED current limit (~2 mA).", "綠色 LED 限流電阻（約 2 mA）。"),
 "Q4": T("Holds U2 in reset while the latch shows NORMAL.", "鎖存器為正常狀態時讓 U2 保持重置。"),
 "R16": T("Q4 base resistor.", "Q4 基極電阻。"),
 "R17": T("U2 RESET pull-up (TIMER_ENABLE).", "U2 RESET 上拉電阻（TIMER_ENABLE）。"),
 "U2": T("NE555 beep oscillator (~1.9 Hz).", "NE555 嗶聲振盪器（約 1.9 Hz）。"),
 "C8": T("U2 decoupling capacitor.", "U2 去耦電容。"),
 "R9": T("Oscillator resistor RA.", "振盪電阻 RA。"),
 "R10": T("Oscillator resistor RB.", "振盪電阻 RB。"),
 "C4": T("Beep-rate capacitor.", "嗶聲頻率電容。"),
 "C5": T("U2 control-voltage filter.", "U2 控制電壓濾波電容。"),
 "Q3": T("Buzzer driver transistor.", "蜂鳴器驅動電晶體。"),
 "R11": T("Q3 base resistor.", "Q3 基極電阻。"),
 "R12": T("Q3 base pull-down.", "Q3 基極下拉電阻。"),
 "D4": T("Buzzer flyback clamp (Schottky, same type as D1).", "蜂鳴器續流保護二極體（蕭特基，與 D1 同型號）。"),
 "BZ1": T("9 V active buzzer on flying leads.", "9 V 有源蜂鳴器（外接導線）。"),
 "J1": T("Power input header: pin 1 = VIN, pin 2 = GND. On the ELVIS: SUPPLY+ to pin 1, GROUND to pin 2. With a 9 V battery: the horizontal (I-type) snap's red lead to pin 1, black lead to pin 2.",
           "電源輸入排針：第 1 腳 VIN、第 2 腳 GND。接 ELVIS：SUPPLY+ 接第 1 腳、GROUND 接第 2 腳。接 9 V 電池：橫式（一字形）電池扣紅線接第 1 腳、黑線接第 2 腳。"),
 "J2": T("Reed switch header.", "磁簧開關排針。"),
 "J3": T("Buzzer header: pin 1 = +9V, pin 2 = buzzer −.", "蜂鳴器排針：第 1 腳 +9V、第 2 腳蜂鳴器負極。"),
 "U5": T("Y213 Hall-effect magnet sensor (replaces the reed switch), powered from ELVIS +5V. OUT goes low when the magnet is near.", "Y213 霍爾磁感測器（取代磁簧開關），由 ELVIS +5V 供電。磁鐵靠近時 OUT 變低。"),
 "C13": T("Hall sensor supply bypass, right at its pins.", "霍爾感測器電源旁路電容，緊靠其腳位。"),
 "R20": T("Pull-up on Hall OUT to +5V (needed if the output is open-drain, harmless if push-pull).", "霍爾 OUT 上拉到 +5V（開汲極輸出時必須，推挽輸出也無害）。"),
 "Q5": T("Common-base level shifter: turns on when Hall OUT is low and pulls REED_WIRE to GND, keeping 9 V away from the sensor.", "共基極電位轉換：霍爾 OUT 為低時導通，把 REED_WIRE 拉到地，並讓 9 V 遠離感測器。"),
 "R21": T("Q5 base bias from +5V.", "Q5 基極偏壓（接 +5V）。"),
}
ICPINS = {
 "U4": ["GND", "TRIG = BUTTON_N", "OUT = GRACE_HIGH", "RESET (+9V)", "CTRL", "THR = GRACE_RC", "DIS = GRACE_RC", "VCC"],
 "U3": ["A in = SENSE", "A in = RESET_N", "A out = SAFE_OR_HELD", "B out = SET_ALARM", "B in = SET_RC", "B in = SET_RC", "VSS (GND)",
        "C in = GRACE_HIGH", "C in = GRACE_HIGH", "C out = RESET_N", "D out = RESET_ACTIVE", "D in = RESET_RC", "D in = RESET_RC", "VDD (+9V)"],
 "U1": ["Q1 = ALARM_ACTIVE", "Q1̅ = NORMAL", "CLK1 (GND)", "R1 = RESET_ACTIVE", "D1 (GND)", "S1 = SET_ALARM", "VSS (GND)",
        "S2 (GND)", "D2 (GND)", "R2 (+9V)", "CLK2 (GND)", "Q2̅ (n.c.)", "Q2 (n.c.)", "VDD (+9V)"],
 "U2": ["GND", "TRIG = TIMING", "OUT = BUZZER_DRIVE", "RESET = TIMER_ENABLE", "CTRL", "THR = TIMING", "DIS = DISCHARGE", "VCC"],
}

CHECKS = {
 "supply": (T("Checkpoint · Supply", "檢查點 · 電源"),
   T("Power on. Measure with the ELVIS DMM (DC V) against GND.", "開啟電源，用 ELVIS 三用電表（直流電壓）對 GND 量測。"),
   [(T("+9V (after D1): across C6", "+9V（D1 之後）：量 C6 兩腳"), T("8.6–8.8 V (9 V minus the ~0.3 V Schottky drop)", "8.6–8.8 V（9 V 減去約 0.3 V 蕭特基壓降）"), "C6.1", "C6.2"),
    (T("VIN (before D1)", "VIN（D1 之前）"), T("9.0 V", "9.0 V"), "D1.2", "C6.2")]),
 "sense": (T("Checkpoint · Door sensor", "檢查點 · 門感測"),
   T("Power on. Probe SENSE to GND.", "開啟電源，量測 SENSE 對 GND。"),
   [(T("Magnet at the reed (door closed)", "磁鐵靠近磁簧（門關）"), T("≈ 0.09 V", "≈ 0.09 V"), "R2.2"),
    (T("Magnet away (door open)", "磁鐵移開（門開）"), T("≈ 8.7 V", "≈ 8.7 V"), "R2.2")]),
 "grace": (T("Checkpoint · Grace timer and calibration", "檢查點 · 寬限計時與校準"),
   T("Probe U4 pin 3. Time release-to-low with the ELVIS Scope (CH0, 1 s/div, rising-edge trigger) or a stopwatch, and turn RV1 until it is about 3.1 s.",
     "量測 U4 第 3 腳。用 ELVIS 示波器（CH0、1 s/div、上升緣觸發）或碼錶量測放開按鈕到變低的時間，調整 RV1 到約 3.1 秒。"),
   [(T("Button not pressed", "未按按鈕"), T("≈ 0 V", "≈ 0 V"), "U4.3"),
    (T("Button held", "按住按鈕"), T("≈ 7.5–8 V", "≈ 7.5–8 V"), "U4.3"),
    (T("After release", "放開後"), T("high for ≈ 3.1 s, then 0 V", "維持高電位約 3.1 秒後變 0 V"), "U4.3"),
    (T("Too short / too long", "太短／太長"), T("turn RV1 and re-measure (more resistance = longer)", "調整 RV1 再量（電阻越大時間越長）"), None)]),
 "gates": (T("Checkpoint · Gate outputs", "檢查點 · 邏輯閘輸出"),
   T("Power on and wait more than 4 s without touching RESET.", "開啟電源，不碰 RESET，等待 4 秒以上。"),
   [(T("SET_ALARM, door closed", "SET_ALARM，門關"), T("≈ 0 V", "≈ 0 V"), "U3.4"),
    (T("SET_ALARM, door open", "SET_ALARM，門開"), T("≈ 8.7 V", "≈ 8.7 V"), "U3.4"),
    (T("SET_ALARM, door open while RESET held or within 3 s of release", "SET_ALARM，按住 RESET 或放開 3 秒內開門"), T("≈ 0 V", "≈ 0 V"), "U3.4"),
    (T("RESET_ACTIVE, idle", "RESET_ACTIVE，平時"), T("≈ 0 V", "≈ 0 V"), "U3.11"),
    (T("RESET_ACTIVE, RESET held and 3 s after release", "RESET_ACTIVE，按住及放開後 3 秒內"), T("≈ 8.7 V", "≈ 8.7 V"), "U3.11")]),
 "latch": (T("Checkpoint · Latch", "檢查點 · 鎖存器"),
   T("Startup: door closed, hold RESET ≥ 0.1 s, release, wait more than 4 s.", "開機程序：門關上，按住 RESET 至少 0.1 秒後放開，等待 4 秒以上。"),
   [(T("Q (ALARM_ACTIVE), normal", "Q（ALARM_ACTIVE），正常"), T("≈ 0 V", "≈ 0 V"), "U1.1"),
    (T("Q̅ (NORMAL), normal", "Q̅（NORMAL），正常"), T("≈ 8.7 V", "≈ 8.7 V"), "U1.2"),
    (T("Open the door", "打開門"), T("pin 1 → 8.7 V, pin 2 → 0 V", "第 1 腳 → 8.7 V，第 2 腳 → 0 V"), "U1.1"),
    (T("Close the door again", "再關上門"), T("stays latched", "維持警報狀態"), "U1.1"),
    (T("Press RESET", "按 RESET"), T("back to normal", "回到正常"), "U1.1")]),
 "leds": (T("Checkpoint · LEDs", "檢查點 · LED"), T("Repeat the startup sequence.", "重做開機程序。"),
   [(T("Normal", "正常"), T("green on, red off", "綠燈亮、紅燈滅"), None),
    (T("Door opened (outside grace)", "開門（寬限時間外）"), T("red on, green off, stays on after closing", "紅燈亮、綠燈滅，關門後仍亮"), None),
    (T("RESET", "按 RESET"), T("green on again", "綠燈恢復"), None)]),
 "osc": (T("Checkpoint · Oscillator", "檢查點 · 振盪器"),
   T("ELVIS Scope CH0 probe on U2 pin 3, 200 ms/div.", "ELVIS 示波器 CH0 探棒接 U2 第 3 腳，200 ms/div。"),
   [(T("Normal", "正常"), T("flat ≈ 0 V", "平穩 ≈ 0 V"), "U2.3"),
    (T("Alarm latched", "警報鎖住"), T("square wave ≈ 1.9 Hz (0.30 s high / 0.23 s low)", "方波約 1.9 Hz（高 0.30 秒／低 0.23 秒）"), "U2.3")]),
 "final": (T("Final test", "最終測試"), T("Close the door, hold RESET 0.1 s, release, wait 4 s.", "關門，按住 RESET 0.1 秒後放開，等待 4 秒。"),
   [(T("Open door", "開門"), T("red LED and beeping at ≈ 1.9 Hz within a few ms", "數毫秒內紅燈亮並以約 1.9 Hz 嗶嗶響"), None),
    (T("Close door", "關門"), T("keeps beeping (latched)", "持續響（已鎖住）"), None),
    (T("Press RESET", "按 RESET"), T("silent, green LED", "安靜、綠燈亮"), None),
    (T("Hold RESET, open, release, close within 3 s", "按住 RESET、開門、放開、3 秒內關門"), T("stays silent", "保持安靜"), None),
    (T("Hold RESET, open, release, leave open", "按住 RESET、開門、放開、門保持開著"), T("alarms after ≈ 3.1 s", "約 3.1 秒後警報"), None),
    (T("Supply current (ELVIS VPS readout)", "供電電流（ELVIS VPS 讀值）"), T("≈ 14–24 mA idle, up to ≈ 55 mA beeping", "待機約 14–24 mA，鳴響時最高約 55 mA"), None)]),
 "short": (T("Checkpoint · No shorts (power off)", "檢查點 · 無短路（不通電）"),
   T("Power OFF, chips not in their sockets. ELVIS DMM on continuity / Ω.", "不通電、晶片尚未插入 IC 座。ELVIS 三用電表切到導通／Ω 檔。"),
   [(T("+9V to GND (across C6): no short", "+9V 對 GND（量 C6 兩腳）：不可短路"), T("no steady beep (one short chirp = C6 charging, OK)", "不可持續嗶聲（剛碰到時短嗶一下是 C6 在充電，正常）"), "C6.1", "C6.2"),
    (T("VIN to GND: no short", "VIN 對 GND：不可短路"), T("no steady beep (one short chirp = C6 charging, OK)", "不可持續嗶聲（剛碰到時短嗶一下是 C6 在充電，正常）"), "D1.2", "C6.2")] +
   [(T(f"+9V reaches {u} pin {n} ({nm}, empty socket)", f"+9V 有接到 {u} 第 {n} 腳（{nm}，空 IC 座）"), T("beeps (≈ 0 Ω)", "嗶聲（約 0 Ω）"), f"{u}.{n}", "C6.1")
    for u, n, nm in (("U1", 14, "VDD"), ("U2", 8, "VCC"), ("U3", 14, "VDD"), ("U4", 8, "VCC"))] +
   [(T(f"GND reaches {u} pin {n} ({nm}, empty socket)", f"GND 有接到 {u} 第 {n} 腳（{nm}，空 IC 座）"), T("beeps (≈ 0 Ω)", "嗶聲（約 0 Ω）"), f"{u}.{n}", "C6.2")
    for u, n, nm in (("U1", 7, "VSS"), ("U2", 1, "GND"), ("U3", 7, "VSS"), ("U4", 1, "GND"))]),
}
STAGE = {
 "prep": T("Turn the PROTOTYPING BOARD POWER switch OFF (back of the ELVIS) and keep it off whenever you insert parts. Open NI ELVISmx Instrument Launcher → Variable Power Supplies and set SUPPLY+ to 9.00 V (SUPPLY− stays 0 V). Do not connect the 9 V battery while the ELVIS powers the circuit.",
           "關閉 ELVIS 背面的 PROTOTYPING BOARD POWER 開關，插入零件時都保持關閉。開啟 NI ELVISmx Instrument Launcher → Variable Power Supplies，將 SUPPLY+ 設為 9.00 V（SUPPLY− 維持 0 V）。由 ELVIS 供電時不要同時接 9 V 電池。"),
 "power": T("Bring ELVIS SUPPLY+ in through reverse-protection diode D1, then join every + rail together and every − rail together.", "ELVIS SUPPLY+ 經過反接保護二極體 D1 進入電路，並把所有 + 電源軌互相連接、所有 − 電源軌互相連接。"),
 "sensor": T("Reed switch to GND with a 100k pull-up and 1k series resistor, filtered by C1. For bench testing a jumper wire can replace the reed switch: wire in = door closed, wire out = door open.",
             "磁簧開關接地，搭配 100k 上拉電阻與 1k 串聯電阻，並由 C1 濾波。測試時可用跳線代替磁簧開關：插上＝門關，拔掉＝門開。"),
 "grace": T("U4 is an NE555 one-shot. Holding RESET keeps its output high; releasing starts the ~3.1 s grace period. Before inserting RV1, set pin 1 to pin 2 to about 80 kΩ with the DMM.",
            "U4 是 NE555 單穩態電路。按住 RESET 時輸出維持高電位；放開後開始約 3.1 秒寬限。插入 RV1 前，先用三用電表把第 1 腳到第 2 腳調到約 80 kΩ。"),
 "gates": T("Four Schmitt NAND gates: door-open detect, set filter, reset inverter and reset filter.", "四個施密特 NAND 閘：開門偵測、觸發濾波、重置反相與重置濾波。"),
 "latch": T("Flip-flop 1 is the alarm set/reset latch; flip-flop 2 is unused and its inputs are tied off.", "第 1 組正反器作為警報設定／重置鎖存器；第 2 組未使用，輸入全部固定。"),
 "leds": T("Q1 drives the red ALARM LED from Q; Q2 drives the green NORMAL LED from Q̅.", "Q1 由 Q 驅動紅色警報 LED；Q2 由 Q̅ 驅動綠色正常 LED。"),
 "osc": T("U2 is an NE555 astable at ≈ 1.9 Hz. Q4 holds U2 in reset while the latch shows NORMAL.", "U2 是約 1.9 Hz 的 NE555 無穩態振盪器。鎖存器為正常狀態時，Q4 讓 U2 保持重置。"),
 "buzzer": T("Q3 switches the active buzzer; D4 clamps its voltage spike.", "Q3 開關有源蜂鳴器；D4 吸收其反向突波。"),
}

# ------------------------------------------------------------------ layout builder
class Layout:
    def __init__(self, key, name, kind, desc):
        self.key, self.name, self.kind, self.desc = key, name, kind, desc
        self.steps, self.parts, self.wn = [], [], 0
    def stage(self, title, text): self.steps.append({"type": "stage", "title": title, "text": text})
    def check(self, key):
        t, x, rows = CHECKS[key]
        self.steps.append({"type": "check", "title": t, "text": x, "probes": [dict({"where": r[0], "expect": r[1], "probe": r[2]}, **({"black": r[3]} if len(r) > 3 else {})) for r in rows]})
    def part(self, ref, kind, leads, **kw):
        p = {"id": ref, "ref": ref, "kind": kind, "value": kw.pop("value", VALUE.get(ref, "")),
             "leads": [{"pin": str(a), "label": b, "loc": c} for a, b, c in leads], "role": ROLE.get(ref)}
        p.update(kw); self.parts.append(p); self.steps.append({"type": "part", "part": ref}); return p
    def wire(self, a, b, color=None, text=None, **kw):
        self.wn += 1
        return self.part(f"W{self.wn}", "wire", [("1", "", a), ("2", "", b)], value="", color=color, text=text, **kw)

# ---------------- breadboard geometry
ROWZ = {"a": 3, "b": 4, "c": 5, "d": 6, "e": 7, "f": 10, "g": 11, "h": 12, "i": 13, "j": 14}
RAILZ = {"TP": 0, "TN": 1, "BN": 16, "BP": 17}
RAIL_NET = {"TP": "+9V", "TN": "GND", "BP": "+9V", "BN": "GND"}
RAIL_NAME = {"TP": T("top + rail", "上方 + 電源軌"), "TN": T("top − rail", "上方 − 電源軌"),
             "BP": T("bottom + rail", "下方 + 電源軌"), "BN": T("bottom − rail", "下方 − 電源軌")}
TOP_ROWS, BOT_ROWS = "edcba", "fghij"
ELVIS_BB = {"SUPPLY+": (-6.5, 4.5), "GROUND": (-6.5, 7.0), "+5V": (-6.5, 2.0)}
ELVIS_PB = {"SUPPLY+": (-6.5, 21.5), "GROUND": (-6.5, 24.0)}

def ic_leads(ref, col, npins):
    half = npins // 2; out = []
    for k in range(1, npins + 1):
        out.append((str(k), ICPINS[ref][k - 1], f"B{col + k - 1}f" if k <= half else f"T{col + (npins - k)}e"))
    return out

def define_breadboard(L, M, two):
    """Author the build in 'compact' coordinates; M() maps each location onto the real board(s)."""
    W = lambda a, b, color=None, text=None: L.wire(M(a), M(b), color, text)
    P = lambda ref, kind, leads, **kw: L.part(ref, kind, [(a, b, M(c)) for a, b, c in leads], **kw)
    L.stage(T("0 · Prepare the ELVIS II+", "0 · 準備 ELVIS II+"),
            T(STAGE["prep"]["en"] + (" Use two full breadboards: Board A (logic) above Board B (timers and outputs), column 1 on your left." if two else " Place the breadboard with column 1 on your left and the + / − rails along the top and bottom."),
              STAGE["prep"]["zh"] + ("使用兩塊完整麵包板：A 板（邏輯）在上、B 板（計時器與輸出）在下，第 1 欄在左邊。" if two else "麵包板第 1 欄放在左邊，+／− 電源軌在上下兩側。")))
    L.stage(T("1 · Power rails", "1 · 電源軌"), STAGE["power"])
    tie = T("Joins two rails of the same polarity so both carry the same supply.", "連接兩條同極性的電源軌，讓兩邊都有相同電源。")
    if two:
        for a, b, c in [("A|TP:2", "A|BP:2", "red"), ("A|TN:3", "A|BN:3", "black"), ("A|TP:62", "A|BP:62", "red"), ("A|TN:63", "A|BN:63", "black"),
                        ("A|BP:5", "B|TP:5", "red"), ("A|BN:6", "B|TN:6", "black"),
                        ("B|TP:2", "B|BP:2", "red"), ("B|TN:3", "B|BN:3", "black"), ("B|TP:62", "B|BP:62", "red"), ("B|TN:63", "B|BN:63", "black")]:
            L.wire(a, b, c, tie if a[0] == b[0] else T("Carries +9V / GND from Board A down to Board B.", "把 +9V／GND 從 A 板送到 B 板。"))
    else:
        for a, b, c in [("TP:2", "BP:2", "red"), ("TN:3", "BN:3", "black"), ("TP:62", "BP:62", "red"), ("TN:63", "BN:63", "black")]:
            W(a, b, c, tie)
    W("ELVIS:GROUND", "TN:1", "black", T("ELVIS GROUND header pin to the − rail.", "ELVIS GROUND 接到 − 電源軌。"))
    W("ELVIS:SUPPLY+", "T1", "orange", T("ELVIS SUPPLY+ (variable supply) to the VIN strip, before the diode.", "ELVIS SUPPLY+（可調電源）接到 VIN（二極體之前）。"))
    P("D1", "diode", [("2", "A", "T1"), ("1", "K", "TP:5!")], dtype="schottky")   # lies flat on a diagonal, in clear view
    P("C6", "ecap", [("1", "+", "TP:8!"), ("2", "−", "TN:8!")], dia=6.3)
    P("C11", "ccap", [("1", "", "TP:10!"), ("2", "", "TN:10!")])
    L.check("supply")
    L.stage(T("2 · Door sensor input", "2 · 門感測輸入"), STAGE["sensor"])
    P("R1", "res", [("1", "", "BP:10"), ("2", "", "B10")])
    P("R2", "res", [("1", "", "B7"), ("2", "", "B10")])
    P("C1", "ccap", [("1", "", "B10"), ("2", "", "BN:11")])
    P("SW2", "reed", [("1", "", "B7"), ("2", "", "BN:7")], off=M("OFF:7"))
    L.check("sense")
    L.stage(T("3 · RESET button and grace timer (U4)", "3 · RESET 按鈕與寬限計時器（U4）"), STAGE["grace"])
    P("U4", "ic", ic_leads("U4", 50, 8), npins=8)
    W("T50", "TP:50", "red"); W("B53", "BP:53", "red"); W("B50", "BN:50", "black")
    P("C12", "ccap", [("1", "", "T53"), ("2", "", "TN:53")])
    P("R18", "res", [("1", "", "TP:45"), ("2", "", "T45")])
    P("RV1", "pot", [("1", "1", "T45"), ("2", "2", "T46"), ("3", "3", "T47")])
    W("T46", "T47", "yellow"); W("T47", "T51", "yellow"); W("T51", "T52", "yellow")
    P("C10", "ecap", [("1", "+", "T52"), ("2", "−", "TN:52")], dia=5)
    P("D7", "diode", [("2", "A", "T47"), ("1", "K", "B47")], dtype="signal")
    P("R5", "res", [("1", "", "B51"), ("2", "", "BP:51")])
    P("R19", "res", [("1", "", "B51"), ("2", "", "B47")])
    P("SW1", "button", [("2", "", "B51"), ("1", "", "BN:49")], off=M("OFF:49"))
    L.check("grace")
    L.stage(T("4 · Logic gates (U3 CD4093)", "4 · 邏輯閘（U3 CD4093）"), STAGE["gates"])
    P("U3", "ic", ic_leads("U3", 10, 14), npins=14)
    W("T10", "TP:10", "red"); W("B16", "BN:16", "black")
    P("C9", "ccap", [("1", "", "T10"), ("2", "", "TN:12")])
    W("T15", "T16", "white"); W("B52", "T15", "white")
    W("T14", "B11", "blue"); W("T11", "T12", "green")
    P("R6", "res", [("1", "", "T14"), ("2", "", "T12")])
    P("D3", "diode", [("2", "A", "T14"), ("1", "K", "T19")], dtype="signal")
    P("R7", "res", [("1", "", "T19"), ("2", "", "T12")])
    P("C3", "ccap", [("1", "", "T11"), ("2", "", "TN:14")])
    W("B14", "B15", "green")
    P("R3", "res", [("1", "", "B12"), ("2", "", "B14")])
    P("D2", "diode", [("2", "A", "B12"), ("1", "K", "B19")], dtype="signal")
    P("R4", "res", [("1", "", "B19"), ("2", "", "B15")])
    P("C2", "ccap", [("1", "", "B15"), ("2", "", "BN:15")])
    L.check("gates")
    L.stage(T("5 · Alarm latch (U1 CD4013)", "5 · 警報鎖存器（U1 CD4013）"), STAGE["latch"])
    P("U1", "ic", ic_leads("U1", 22, 14), npins=14)
    W("T22", "TP:22", "red")
    P("C7", "ccap", [("1", "", "T22"), ("2", "", "TN:23")])
    for a, b in [("B28", "BN:28"), ("B24", "BN:24"), ("B26", "BN:26"), ("T28", "TN:28"), ("T27", "TN:27")]: W(a, b, "black")
    W("T26", "TP:26", "red"); W("T25", "TN:25", "black")
    W("B13", "B27", "orange"); W("T13", "B25", "green")
    L.check("latch")
    L.stage(T("6 · Status LEDs", "6 · 狀態 LED"), STAGE["leds"])
    P("Q1", "npn", [("1", "E", "B30"), ("2", "B", "B31"), ("3", "C", "B32")])
    W("B30", "BN:30", "black")
    if two:   # a resistor cannot reach between boards: carry ALARM_ACTIVE down on a wire first
        L.wire(M("B22"), "B|B2", "orange", T("ALARM_ACTIVE from U1 pin 1 (Board A) down to Board B.", "ALARM_ACTIVE 從 U1 第 1 腳（A 板）接到 B 板。"))
        L.part("R8", "res", [("1", "", "B|B2"), ("2", "", M("B31"))])
    else:
        P("R8", "res", [("1", "", "B22"), ("2", "", "B31")])
    P("D5", "led", [("1", "K", "B32"), ("2", "A", "B33")], color="red")
    P("R13", "res", [("1", "", "BP:33"), ("2", "", "B33")])
    W("B23", "B34", "blue")
    P("Q2", "npn", [("1", "E", "B35"), ("2", "B", "B36"), ("3", "C", "B37")])
    W("B35", "BN:35", "black")
    P("R15", "res", [("1", "", "B34"), ("2", "", "B36")])
    P("D6", "led", [("1", "K", "B37"), ("2", "A", "B38")], color="green")
    P("R14", "res", [("1", "", "BP:38"), ("2", "", "B38")])
    L.check("leds")
    L.stage(T("7 · Beep oscillator (U2 + Q4)", "7 · 嗶聲振盪器（U2 + Q4）"), STAGE["osc"])
    P("Q4", "npn", [("1", "E", "B40"), ("2", "B", "B41"), ("3", "C", "B42")])
    W("B40", "BN:40", "black")
    P("R16", "res", [("1", "", "B34"), ("2", "", "B41")])
    P("R17", "res", [("1", "", "BP:42"), ("2", "", "B42")])
    P("U2", "ic", ic_leads("U2", 58, 8), npins=8)
    W("T58", "TP:58", "red"); W("B58", "BN:58", "black")
    P("C8", "ccap", [("1", "", "T58"), ("2", "", "TN:57")])
    P("R9", "res", [("1", "", "TP:59"), ("2", "", "T59")])
    P("R10", "res", [("1", "", "T59"), ("2", "", "T60")])
    W("B59", "T60", "yellow")
    P("C4", "ecap", [("1", "+", "T60"), ("2", "−", "TN:60")], dia=5)
    P("C5", "ccap", [("1", "", "T61"), ("2", "", "TN:61")])
    W("B42", "B61", "orange")
    L.check("osc")
    L.stage(T("8 · Buzzer driver", "8 · 蜂鳴器驅動"), STAGE["buzzer"])
    P("Q3", "npn", [("1", "E", "B54"), ("2", "B", "B55"), ("3", "C", "B56")])
    W("B54", "BN:54", "black")
    P("R11", "res", [("1", "", "B60"), ("2", "", "B55")])
    P("R12", "res", [("1", "", "B55"), ("2", "", "BN:55")])
    P("D4", "diode", [("1", "K", "BP:56"), ("2", "A", "B56")], dtype="schottky")
    P("BZ1", "buzzer", [("1", "+", "BP:57"), ("2", "−", "B56")], off=M("OFF:57"))
    L.check("final")

def spacious_col(c):
    if c <= 9: return "A", c
    if c <= 19: return "A", c + 4
    if c <= 28: return "A", c + 8
    if c == 34: return "B", 19                      # NORMAL hub between Q2 and Q4
    for lo, hi, off in [(29, 33, -26), (35, 38, -21), (39, 42, -18), (43, 49, -15), (50, 53, -13), (54, 57, -10), (58, 61, -7)]:
        if lo <= c <= hi: return "B", c + off
    raise ValueError(c)

def mapper(two):
    def M(loc):
        if loc.startswith("ELVIS:") or "|" in loc: return loc
        if loc.startswith("OFF:"):
            c = int(loc[4:]); b, nc = spacious_col(c) if two else ("A", c)
            return [nc, (24 if two else 0) + 23]
        if ":" in loc:
            rail, c = loc.split(":"); fx = "!" if c.endswith("!") else ""; c = int(c.rstrip("!"))
            b, nc = spacious_col(c) if two else ("A", c)
            return f"{b}|{rail}:{nc}{fx}"
        half, rest = loc[0], loc[1:]; row = rest[-1] if rest[-1].isalpha() else ""
        c = int(rest.rstrip("abcdefghij"))
        b, nc = spacious_col(c) if two else ("A", c)
        return f"{b}|{half}{nc}{row}"
    return M

def resolve_breadboard(L, boards, errors):
    """Assign rows, world coordinates, display names and connectivity nodes."""
    multi = len(boards) > 1
    used, fill = {}, {}
    def parse(loc):
        if loc.startswith("ELVIS:"): return {"node": loc, "elvis": loc[6:]}
        b, rest = loc.split("|")
        if ":" in rest:
            rail, c = rest.split(":")
            return {"node": f"{b}.{rail}", "board": b, "rail": rail, "col": int(c), "hole": f"{b}.{rail}:{c}"}
        half, body = rest[0], rest[1:]
        row = body[-1] if body[-1].isalpha() else None
        col = int(body.rstrip("abcdefghij"))
        return {"node": f"{b}.{half}{col}", "board": b, "half": half, "col": col, "row": row}
    leads = [(p, l) for p in L.parts for l in p["leads"]]
    for explicit in (True, False):
        for p, l in leads:
            info = parse(l["loc"])
            if "half" in info:
                if (info["row"] is not None) != explicit: continue
                if info["row"] is None:
                    taken = fill.setdefault(info["node"], set())
                    free = [r for r in (TOP_ROWS if info["half"] == "T" else BOT_ROWS) if r not in taken]
                    if not free: errors.append(f"{L.key}: strip {info['node']} full ({p['ref']})"); continue
                    info["row"] = free[0]
                fill.setdefault(info["node"], set()).add(info["row"])
                info["hole"] = f"{info['board']}.{info['row']}{info['col']}"
            elif not explicit: continue
            if "hole" in info:
                if not 1 <= info["col"] <= 63: errors.append(f"{L.key}: {p['ref']} column {info['col']} out of range")
                if info["hole"] in used: errors.append(f"{L.key}: hole {info['hole']} used by {used[info['hole']]} and {p['ref']}")
                used[info["hole"]] = p["ref"]
            l.update(info)
    for p, l in leads:
        if "elvis" in l:
            l["w"] = list(ELVIS_BB[l["elvis"]]); l["name"] = T("ELVIS " + l["elvis"], "ELVIS " + l["elvis"]); continue
        z0 = boards[l["board"]]
        pre = (l["board"] + " ") if multi else ""
        preZ = (l["board"] + " 板 ") if multi else ""
        if "rail" in l:
            l["w"] = [l["col"], z0 + RAILZ[l["rail"]]]
            l["name"] = T(f"{pre}{RAIL_NAME[l['rail']]['en']} · col {l['col']}", f"{preZ}{RAIL_NAME[l['rail']]['zh']} · 第 {l['col']} 欄")
        else:
            l["w"] = [l["col"], z0 + ROWZ[l["row"]]]
            l["name"] = T(f"{pre}{l['row']}{l['col']}", f"{preZ}{l['row']}{l['col']}")
        l["key"] = f"{l['w'][0]},{l['w'][1]}"
    holes = []
    for b, z0 in boards.items():
        for c in range(1, 64):
            for r, z in ROWZ.items():
                holes.append([c, z0 + z, f"{b}." + ("T" if z < 8.5 else "B") + str(c), (f"{b} " if multi else "") + f"{r}{c}"])
            for rail, z in RAILZ.items():
                holes.append([c, z0 + z, f"{b}.{rail}", (f"{b} " if multi else "") + ("top " if rail[0] == "T" else "bottom ") + ("+" if rail[1] == "P" else "−") + f" · {c}"])
    L.holes = holes
    L.wireUnion = [(p["leads"][0]["node"], p["leads"][1]["node"]) for p in L.parts if p["kind"] == "wire"]
    L.fixed = {f"{b}.{r}": n for b in boards for r, n in RAIL_NET.items()}

# ---------------- perfboard
def alpha(n):
    s = ""
    while n: n, k = divmod(n - 1, 26); s = chr(65 + k) + s
    return s
PB_NAMING = {"col": False}      # True on the green 34 x 52 board: column letter (A–Z, then A′–Z′ as printed twice on the long edge) + row number
def colname(x): return chr(65 + (x - 1) % 26) + ("′" if x > 26 else "")
def pname(xy): return f"{colname(xy[0])}{xy[1]}" if PB_NAMING["col"] else f"{alpha(xy[1])}{xy[0]:02}"

def define_perfboard(L, errors):
    d = json.loads(PERF.read_text())
    PB_NAMING["col"] = d.get("naming") == "col"; L.pbStyle = d.get("style"); L.battery = d.get("power") == "battery"
    KIND = {"R": "res", "C": "ccap", "CP": "ecap", "D": "diode", "LED": "led", "NPN": "npn", "DIP": "ic", "Pot": "pot", "J": "header", "TP": "testpin", "Tact4": "tact4", "Reed": "reed"}
    LABEL = {"diode": {"1": "K", "2": "A"}, "led": {"1": "K", "2": "A"}, "ecap": {"1": "+", "2": "−"}, "npn": {"1": "E", "2": "B", "3": "C"}, "pot": {"1": "1", "2": "2", "3": "3"}}
    byref = {p["ref"]: p for p in d["parts"]}
    # put the ELVIS power terminals and the buzzer just off the board edge nearest J1 / J3, so their leads never cross the board
    def outside(ref, gap):
        (x1, y1), (x2, y2) = byref[ref]["pins"]["1"], byref[ref]["pins"]["2"]
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        dist = {"L": cx - 1, "R": d["cols"] - cx, "T": cy - 1, "B": d["rows"] - cy}
        side = min(dist, key=dist.get)
        return side, cx, cy, {"L": (1 - gap, cy), "R": (d["cols"] + gap, cy), "T": (cx, 1 - gap), "B": (cx, d["rows"] + gap)}[side]
    side, cx, cy, (ex, ey) = outside("J1", 6 if d.get("style") == "green" else 4.5)
    if side in "LR": ELVIS_PB.update({"SUPPLY+": (ex, cy - 1.25), "GROUND": (ex, cy + 1.25)})
    else:
        x1, x2 = byref["J1"]["pins"]["1"][0], byref["J1"]["pins"]["2"][0]; sgn = 1 if x2 >= x1 else -1
        ELVIS_PB.update({"SUPPLY+": (cx - 2.5 * sgn, ey), "GROUND": (cx + 2.5 * sgn, ey)})
    bside, bcx, bcy, (btx, bty) = outside("J1", 4.6 if d.get("style") == "green" else 3)
    BAT_OFF = [btx, bty]; BAT_DIR = {"L": [1, 0], "R": [-1, 0], "T": [0, 1], "B": [0, -1]}[bside]   # snap end points at the board
    side, cx, cy, (bx, by) = outside("J3", 9.5 if d.get("style") == "green" else 7)
    BUZ_OFF = [bx, by - 2]            # the template draws the buzzer body 2 units below its anchor
    L.stage(T("0 · Before you start", "0 · 開始之前"),
            T((f"Double-sided plated perfboard, {d['cols']} columns × {d['rows']} rows, viewed from the component side. Hole names follow the board's own print: column letter (long edge: A–Z, then A–Z again, written A′–Z′ here) + row number (short edge, 1–{d['rows']}), e.g. A1 = top-left corner. Mark the A1 corner before flipping the board: the solder side is mirrored left–right, so always find pads by name. "
               if PB_NAMING["col"] else
               f"Separate-hole perfboard, {d['cols']} columns × {d['rows']} rows (A–{alpha(d['rows'])}), viewed from the component side. Hole names are row letter + column number (A01 = top-left). Mark A01 before flipping the board: the solder side is mirrored left–right, so always find pads by name. ") +
              ("Order: (A) solder every part, sockets empty; (B) lay every jumper; then, zone by zone, make that zone's solder bridges, insert its chip and run its check before the next zone. A fault is then always in the zone you just bridged."
               if d.get("order") == "parts_first" else
               "Build one zone at a time: solder that zone's parts, then right away the connections they need (listed after them), insert its chip, and run its check before starting the next zone. A fault is then always in the zone you just built."),
              (f"雙面鍍孔洞洞板，{d['cols']} 欄 × {d['rows']} 列，從元件面看。孔位名稱照板子上的印字：欄字母（長邊：A–Z 再一輪 A–Z，第二輪這裡寫成 A′–Z′）＋列號（短邊 1–{d['rows']}），例如 A1＝左上角。翻面前先在 A1 角做記號：焊接面左右相反，請一律依孔位名稱找焊點。"
               if PB_NAMING["col"] else
               f"獨立焊盤洞洞板，{d['cols']} 欄 × {d['rows']} 列（A–{alpha(d['rows'])}），從元件面看。孔位名稱為列字母＋欄號（A01＝左上角）。翻面前先在 A01 做記號：焊接面左右相反，請一律依孔位名稱找焊點。") +
              ("順序：（A）先焊所有零件，IC 座先空著；（B）再拉所有跳線；然後一區一區焊該區的錫橋、插上該區晶片、做完該區檢查再進下一區。這樣出問題時一定在剛焊錫橋的那一區。"
               if d.get("order") == "parts_first" else
               "一次只做一區：焊好該區零件，接著馬上焊它們需要的連線（列在零件之後），插上該區晶片，做完該區檢查再進下一區。這樣出問題時一定在剛做的那一區。")))
    from zoned_layout import ZONES
    ZONE_OF = {"D1": "Z1", "C6": "Z1", "C11": "Z1", "J1": "Z1",
               "R1": "Z2", "R2": "Z2", "C1": "Z2", "J2": "Z2", "SW2": "Z2",
               "U4": "Z3", "C12": "Z3", "R18": "Z3", "RV1": "Z3", "C10": "Z3", "D7": "Z3", "R5": "Z3", "R19": "Z3", "SW1": "Z3",
               "U3": "Z4", "C9": "Z4", "R6": "Z4", "D3": "Z4", "R7": "Z4", "C3": "Z4", "R3": "Z4", "D2": "Z4", "R4": "Z4", "C2": "Z4",
               "U1": "Z5", "C7": "Z5",
               "Q1": "Z6", "R8": "Z6", "D5": "Z6", "R13": "Z6", "Q2": "Z6", "R15": "Z6", "D6": "Z6", "R14": "Z6",
               "Q4": "Z7", "R16": "Z7", "R17": "Z7", "U2": "Z7", "C8": "Z7", "R9": "Z7", "R10": "Z7", "C4": "Z7", "C5": "Z7",
               "Q3": "Z8", "R11": "Z8", "R12": "Z8", "D4": "Z8", "J3": "Z8",
               "TP1": "Z1", "TG1": "Z1", "TP2": "Z2", "TP3": "Z3", "TP4": "Z3", "TG2": "Z3", "TP5": "Z4", "TP6": "Z4",
               "TP7": "Z5", "TP8": "Z5", "TG3": "Z5", "TP9": "Z7", "TP10": "Z7", "TG4": "Z7", "TP11": "Z8"}
    ZONE_OF = {k: v for k, v in ZONE_OF.items() if k in byref}
    assert set(ZONE_OF) == set(byref), set(ZONE_OF) ^ set(byref)
    L.tp_net = {(r, "1"): byref[r]["value"] for r in byref if byref[r]["kind"] == "TP"}
    TP_OF = {}
    for r in sorted(byref):
        if byref[r]["kind"] == "TP": TP_OF.setdefault(byref[r]["value"], r)
    ZIDS = [z[0] for z in ZONES]; zi = {z: i for i, z in enumerate(ZIDS)}
    L.zones = [{"id": z, "board": None, "c0": 0, "c1": 0, "color": col, "name": T(*nm)} for z, _, _, _, col, nm in ZONES]
    # ---- schedule every bridge / jumper into the first zone whose parts need it (Steiner subtree of each net's copper tree)
    from collections import deque, defaultdict
    wires = d["wires"]; edges = defaultdict(list)          # net -> [(a, b, wire index)]
    for wi, w in enumerate(wires):
        segs = [w["copperPath"]] if w["bridge"] else [pth for pth in w["paths"] if len(pth) > 1] + [[w["paths"][0][-1], w["paths"][1][-1]]]
        for pth in segs:
            for u, v in zip(pth, pth[1:]): edges[w["net"]].append((tuple(u), tuple(v), wi))
    when = {}
    for net, pins in d["nets"].items():
        adj = defaultdict(list)
        for u, v, wi in edges[net]: adj[u].append((v, wi)); adj[v].append((u, wi))
        for k, z in enumerate(ZIDS):
            placed = [tuple(pp["xy"]) for pp in pins if zi[ZONE_OF[pp["ref"]]] <= k]
            if len(placed) < 2: continue
            src = placed[0]; prev = {src: None}; dq = deque([src])
            while dq:
                u = dq.popleft()
                for v, wi in adj[u]:
                    if v not in prev: prev[v] = (u, wi); dq.append(v)
            for t in placed[1:]:
                x = t
                while x in prev and prev[x] is not None:
                    u, wi = prev[x]; when.setdefault(wi, k); x = u
    for wi in range(len(wires)): when.setdefault(wi, len(ZIDS) - 1)
    lowfirst = {"res": 0, "reed": 1, "diode": 1, "ic": 2, "ccap": 3, "header": 4, "button": 4, "tact4": 4, "pot": 5, "npn": 6, "led": 7, "ecap": 8, "testpin": 9}
    def add_part(ref):
        q = byref[ref]; kind = KIND.get(q["kind"]); pins = sorted(q["pins"].items(), key=lambda kv: (int(kv[0].rstrip("b")), kv[0]))
        if ref == "J1" and L.battery:
            pp = L.part("J1", "battery", [("1", "+", f"P:{q['pins']['1'][0]},{q['pins']['1'][1]}"), ("2", "−", f"P:{q['pins']['2'][0]},{q['pins']['2'][1]}")],
                        off=BAT_OFF, dir=BAT_DIR, value="9 V battery snap",
                        role=T(f"Power input. Solder the snap's RED lead into {pname(tuple(q['pins']['1']))} (J1 pin 1, VIN) and the BLACK lead into {pname(tuple(q['pins']['2']))} (J1 pin 2, GND). Strip ~5 mm, tin the strands, push through from the component side and solder underneath. Leave the battery unclipped until a check says power on.",
                               f"電源輸入。電池扣紅線焊進 {pname(tuple(q['pins']['1']))}（J1 第 1 腳，VIN），黑線焊進 {pname(tuple(q['pins']['2']))}（J1 第 2 腳，GND）。剝線約 5 mm、先上錫，從元件面穿過去、在焊接面焊牢。檢查步驟說「通電」之前先不要扣上電池。"))
            return pp
        if q["kind"] == "Switch leads":
            pp = L.part("SW1", "button", [(k, "", f"P:{v[0]},{v[1]}") for k, v in pins], off=[-7, 17])
        elif q["kind"] == "Tact4":
            lab4 = {"1": "G", "1b": "g", "2": "S", "2b": "s"}
            pp = L.part("SW1", "tact4", [(k, lab4[k], f"P:{v[0]},{v[1]}") for k, v in sorted(q["pins"].items())], common=[["1", "1b"], ["2", "2b"]])
        elif q["kind"] == "TP":
            pp = L.part(ref, "testpin", [("1", "", f"P:{pins[0][1][0]},{pins[0][1][1]}")], value=q["value"],
                        role=T(f"Test pin for {q['value']}: clip the scope probe here." if not ref.startswith("TG") else "GND test pin: clip the scope probe ground here.",
                               f"{q['value']} 測試針：示波器探棒夾這裡。" if not ref.startswith("TG") else "GND 測試針：示波器探棒接地夾夾這裡。"))
        elif kind == "ic":
            pp = L.part(ref, "ic", [(k, ICPINS[ref][int(k) - 1], f"P:{v[0]},{v[1]}") for k, v in pins], npins=len(pins), socket=True)
        else:
            lab = LABEL.get(kind, {}); extra = {}
            if kind == "diode": extra["dtype"] = "signal" if VALUE[ref] == "1N4148" else "schottky"
            if kind == "led": extra["color"] = "red" if ref == "D5" else "green"
            if kind == "reed": extra["value"] = "Y213"
            if kind == "ecap": extra["dia"] = 6.3 if ref == "C6" else 5
            pp = L.part(ref, kind, [(k, lab.get(k, ""), f"P:{v[0]},{v[1]}") for k, v in pins], **extra)
        return pp
    def add_wire(w):
        net = w["net"]; color = solid_color(net, "perfboard")
        if w["bridge"]:
            cp = w["copperPath"]
            return L.wire(f"P:{cp[0][0]},{cp[0][1]}", f"P:{cp[-1][0]},{cp[-1][1]}", color, None, bridge=True, net=net, copper=[[list(q) for q in cp]])
        e1, e2 = w["paths"][0][-1], w["paths"][1][-1]
        return L.wire(f"P:{e1[0]},{e1[1]}", f"P:{e2[0]},{e2[1]}", color, None, bridge=False, net=net, copper=[[list(q) for q in pth] for pth in w["paths"] if len(pth) > 1],
                      span=abs(e1[0] - e2[0]) + abs(e1[1] - e2[1]))     # hole pitches between the two ends (2.54 mm each)
    j = {r: byref[r]["pins"] for r in ("J1", "J2", "J3") if r in byref}
    if "J2" not in byref: L.replaced = ["J2"]           # Y213 is soldered straight into the board instead
    hp = lambda r, k: "P:%d,%d" % tuple(j[r][k])
    ZSTAGE = {"Z1": "power", "Z2": "sensor", "Z3": "grace", "Z4": "gates", "Z5": "latch", "Z6": "leds", "Z7": "osc", "Z8": "buzzer"}
    CHIP = {"Z3": "U4 (NE555)", "Z4": "U3 (CD4093)", "Z5": "U1 (CD4013)", "Z7": "U2 (NE555)"}
    zc = getattr(L, "zone_checks", {})
    PF = d.get("order") == "parts_first"     # solder every part first, then every jumper, then the solder bridges zone by zone (with the checks)
    if PF:
        L.stage(T("A · Solder all the parts", "A · 先焊所有零件"),
                T("Solder every part now, lowest first (resistors and diodes, then IC sockets, small capacitors, switches, trimmer, transistors, LEDs, electrolytics). Put sockets in empty: the chips go in later, zone by zone, before each check. Only solder each lead to its own pad; do not join pads yet. Trim the leads short afterwards, but leave enough of each pad free for the bridges.",
                  "先把所有零件焊上，從最低的開始（電阻與二極體 → IC 座 → 小電容 → 開關 → 可調電阻 → 電晶體 → LED → 電解電容）。IC 座先不要插晶片，晶片之後在各區檢查前才插。每隻腳只焊在自己的焊盤上，先不要把焊盤連起來。焊完剪短引腳，焊盤要留空間給之後的錫橋。"))
        order = sorted(byref, key=lambda r: (lowfirst.get(KIND.get(byref[r]["kind"], "button"), 4), zi[ZONE_OF[r]], r))
        for r in order:
            pp = add_part(r); pp["zone"] = ZONE_OF[r]
        L.stage(T("B · Lay all the jumpers", "B · 再拉所有跳線"),
                T("Insulated jumper wires on the component side, each straight along a row or column. Push each end through its hole, bend it flat underneath and solder it to that pad only. None of them pass under a part.",
                  "在元件面拉絕緣跳線，每條都沿著一列或一欄拉直。兩端穿過孔，在焊接面壓平，只焊在該孔的焊盤上。跳線都不會經過零件底下。"))
        jl = sorted([wi for wi in range(len(wires)) if not wires[wi]["bridge"]], key=lambda wi: (when[wi], wires[wi]["net"], wi))
        spans = []; by_col = {}
        for wi in jl:
            pp = add_wire(wires[wi]); pp["zone"] = ZIDS[when[wi]]; spans.append(pp["span"]); by_col.setdefault(pp["color"], []).append(pp["span"])
        from collections import Counter
        order_c = [c for c in ("red", "black", "yellow", "white") if c in by_col]
        def cut_en(c):
            v = by_col[c]; return f"{COLOR_NAME[c]['en'].upper()} {len(v)} ({', '.join(f'{n}×{h}' for h, n in sorted(Counter(v).items()))}; {sum(v)*0.254:.1f} cm)"
        def cut_zh(c):
            v = by_col[c]; return f"{COLOR_NAME[c]['zh']}線 {len(v)} 條（{'、'.join(f'{h} 格 ×{n}' for h, n in sorted(Counter(v).items()))}；{sum(v)*0.254:.1f} cm）"
        st = L.steps[-len(jl) - 1]       # the stage B header: add a cut list, per wire colour
        st["text"] = T(st["text"]["en"] + " Solid-core wire: red = +9V, black = GND, yellow and white = signals. Cut list (holes between the two end holes, 2.54 mm each; add about 1 cm for the two legs): " + "; ".join(cut_en(c) for c in order_c) + f" — {len(spans)} jumpers, {sum(spans)} holes ≈ {sum(spans)*0.254:.1f} cm (+ ≈ {len(spans)} cm for legs).",
                       st["text"]["zh"] + "單芯線顏色：紅＝+9V、黑＝GND、黃與白＝訊號線。剪線清單（兩端孔之間的格數，每格 2.54 mm；剪線時另加約 1 cm 給兩端彎腳）：" + "；".join(cut_zh(c) for c in order_c) + f"——共 {len(spans)} 條、{sum(spans)} 格 ≈ {sum(spans)*0.254:.1f} cm（彎腳另加約 {len(spans)} cm）。")
    for k, z in enumerate(ZIDS):
        txt = STAGE[ZSTAGE[z]]
        if z == "Z1" and L.battery:
            txt = T("Power comes from a 9 V battery on an I-type snap soldered into J1 (red = VIN, black = GND), through reverse-protection diode D1. “Power off” in this guide = unclip the battery.",
                    "電源來自 9 V 電池，一字型電池扣焊在 J1（紅線＝VIN、黑線＝GND），經過反接保護二極體 D1 進入電路。本指南中的「關電」＝把電池拔下。")
        chip_en = f" Then, power off, insert {CHIP[z]} into its socket with the notch matching." if z in CHIP else ""
        chip_zh = f"接著在關電狀態下，依缺口方向把 {CHIP[z]} 插入 IC 座。" if z in CHIP else ""
        L.steps.append({"type": "stage", "zone": z, "title": T(*[nm for zz, _, _, _, _, nm in ZONES if zz == z][0]),
                        "text": T(txt["en"] + (" The parts and jumpers are already in: now make this zone's solder bridges on the solder side." if PF else " Solder this zone's parts, then the connections listed right after them.") + chip_en,
                                  txt["zh"] + ("零件和跳線都已焊好：現在在焊接面焊本區的錫橋。" if PF else "先焊本區零件，再焊緊接在後面列出的連線。") + chip_zh)})
        refs = [] if PF else sorted([r for r in byref if ZONE_OF[r] == z], key=lambda r: (lowfirst.get(KIND.get(byref[r]["kind"], "button"), 4), r))
        for r in refs:
            pp = add_part(r); pp["zone"] = z; L.steps[-1]["zone"] = z
        ws = sorted([wi for wi in range(len(wires)) if when[wi] == k and (wires[wi]["bridge"] or not PF)], key=lambda wi: (wires[wi]["net"] not in ("+9V", "GND"), wires[wi]["net"], not wires[wi]["bridge"]))
        for wi in ws:
            pp = add_wire(wires[wi]); pp["zone"] = z; L.steps[-1]["zone"] = z
        if z == "Z1" and L.battery:
            L.check("short"); L.steps[-1]["zone"] = z
            st = L.steps[-1]; st["text"] = T("Battery NOT clipped on, chips not in their sockets yet. Each row says which hole the red lead and the black lead touch.", "電池先不要扣上，晶片也還沒插進 IC 座。下表每一列都寫了紅棒、黑棒各碰哪個孔。")
            L.check("supply"); L.steps[-1]["zone"] = z
            st = L.steps[-1]; st["text"] = T("Clip the 9 V battery onto the snap, then measure each row: red lead on the first hole, black lead on the second (GND).", "把 9 V 電池扣上電池扣，再照下表量：紅棒碰第一個孔，黑棒碰第二個孔（GND）。")
            st["probes"][0]["expect"] = T("VIN minus ≈ 0.3 V (≈ 8.7–9.3 V with a fresh battery)", "VIN 減約 0.3 V（新電池約 8.7–9.3 V）")
            st["probes"][1]["expect"] = T("battery voltage: 9.0–9.6 V fresh; below ≈ 7.5 V replace it", "電池電壓：新電池 9.0–9.6 V；低於約 7.5 V 請更換")
            st["probes"][1].update(where=T("VIN (before D1): across the J1 pads", "VIN（D1 之前）：量 J1 兩個焊點"), probe="J1.1", black="J1.2")
            sh = L.steps[-2]; sh["probes"][1].update(where=T("VIN to GND (across the J1 pads): no short", "VIN 對 GND（量 J1 兩個焊點）：不可短路"), probe="J1.1", black="J1.2")
            continue
        if z == "Z1":
            for args in (("ELVIS:SUPPLY+", hp("J1", "1"), "orange", T("ELVIS SUPPLY+ to J1 pin 1 (VIN).", "ELVIS SUPPLY+ 接 J1 第 1 腳（VIN）。")),
                         ("ELVIS:GROUND", hp("J1", "2"), "black", T("ELVIS GROUND to J1 pin 2.", "ELVIS GROUND 接 J1 第 2 腳。"))):
                pp = L.wire(*args, onto=True); pp["zone"] = z; L.steps[-1]["zone"] = z
            L.check("short"); L.steps[-1]["zone"] = z
            L.check("supply"); L.steps[-1]["zone"] = z
            continue
        if z == "Z2":
            if "J2" in byref:      # older layouts: reed on flying leads to the J2 header
                pp = L.part("SW2", "reed", [("1", "", hp("J2", "1")), ("2", "", hp("J2", "2"))], off=[-7, 3], onto=True, value="Y213"); pp["zone"] = z; L.steps[-1]["zone"] = z
        if z == "Z8":
            pp = L.part("BZ1", "buzzer", [("1", "+", hp("J3", "1")), ("2", "−", hp("J3", "2"))], off=BUZ_OFF, onto=True); pp["zone"] = z; L.steps[-1]["zone"] = z
        if z in zc:
            st = json.loads(json.dumps(zc[z])); st.pop("fixes", None); st.pop("n", None)
            st["probes"] = [r for r in st["probes"] if r["probe"] is None or r["probe"].split(".")[0] in byref or r["probe"].split(".")[0] in ("SW2", "BZ1")]
            for r in st["probes"]:                       # point every probe at the zone's test pin for that net
                if r["probe"]:
                    rf, pn = r["probe"].split("."); net = PIN_NET.get((rf, pn))
                    if net in TP_OF: r["probe"] = TP_OF[net] + ".1"
            if TP_OF:
                st["text"] = T(st["text"]["en"] + " Clip the probe on the test pin listed below and its ground on the nearest TG (GND) pin.",
                               st["text"]["zh"] + "探棒夾在下表列出的測試針，接地夾夾最近的 TG（GND）測試針。")
            else:   # no test pins: probe the solder side directly
                g = pname(tuple(byref["J1"]["pins"]["2"]))
                st["solder_side"] = True
            L.steps.append(st)
    if L.battery:      # no ELVIS power supply on this board: re-word what the zone checks say about it
        for st in L.steps:
            for r in st.get("probes", []):
                w = r["where"]
                if isinstance(w, dict) and w.get("en", "").startswith("Supply current"):
                    r["where"] = T("Supply current (optional: DMM on mA between the battery + terminal and the snap)", "供電電流（選做：三用電表 mA 檔串在電池 + 極和電池扣之間）")
                    r["expect"] = T("≈ 14–24 mA idle, up to ≈ 55 mA beeping — a 9 V battery lasts only about a day of standby", "待機約 14–24 mA，鳴響時最高約 55 mA——一顆 9 V 電池待機大約只撐一天")
    used = {}
    for p in L.parts:
        for l in p["leads"]:
            if l["loc"].startswith("ELVIS:"):
                e = l["loc"][6:]
                l.update(node=l["loc"], elvis=e, w=list(ELVIS_PB[e]), name=T("ELVIS " + e, "ELVIS " + e)); continue
            x, y = map(int, l["loc"][2:].split(","))
            l.update(node=f"P{x},{y}", w=[x, y], key=f"{x},{y}", name=T(pname((x, y)), pname((x, y))), hole=pname((x, y)))
            if p["kind"] != "wire" and not p.get("onto"):
                if l["hole"] in used: errors.append(f"perfboard: {l['hole']} used by {used[l['hole']]} and {p['ref']}")
                used[l["hole"]] = p["ref"]
    union = []
    for p in L.parts:
        if p["kind"] != "wire": continue
        if not p.get("onto") and not p.get("bridge"):
            for l in p["leads"]:
                if l["hole"] in used: errors.append(f"perfboard: jumper end {l['hole']} sits on a component lead ({used[l['hole']]})")
        for path in p.get("copper", []):
            for a, b in zip(path, path[1:]):
                if abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1: errors.append(f"perfboard: non-adjacent copper step {a}->{b}")
                union.append((f"P{a[0]},{a[1]}", f"P{b[0]},{b[1]}"))
        union.append((p["leads"][0]["node"], p["leads"][1]["node"]))
        p["copperNames"] = [[pname(xy) for xy in path] for path in p.get("copper", [])]
    L.wireUnion = union; L.fixed = {}
    L.holes = [[x, y, f"P{x},{y}", pname((x, y))] for x in range(1, d["cols"] + 1) for y in range(1, d["rows"] + 1)]
    L.grid = [d["cols"], d["rows"]]

# ------------------------------------------------------------------ verification
def verify(L, errors):
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for a, b in L.wireUnion: parent[find(a)] = find(b)
    for p in L.parts:                      # pins joined inside a part (4-pin tactile switch pairs)
        for x, y in p.get("common", []):
            na = next(l["node"] for l in p["leads"] if l["pin"] == x); nb = next(l["node"] for l in p["leads"] if l["pin"] == y)
            parent[find(na)] = find(nb)
    group = {}
    def add(node, net, who): group.setdefault(find(node), {}).setdefault(net, []).append(who)
    for node, net in L.fixed.items(): add(node, net, node)
    if not getattr(L, "battery", False): add("ELVIS:SUPPLY+", "VIN", "ELVIS SUPPLY+"); add("ELVIS:GROUND", "GND", "ELVIS GROUND")
    mod = getattr(L, "module", False); NETS = {**PIN_NET, **MODULE_NET} if mod else dict(PIN_NET)
    NETS.update(getattr(L, "tp_net", {}))
    if mod: add("ELVIS:+5V", "+5V", "ELVIS +5V")
    placed = set()
    for p in L.parts:
        if p["kind"] == "wire": continue
        for l in p["leads"]:
            key = (p["ref"], l["pin"][:-1] if l["pin"].endswith("b") and p.get("common") else l["pin"])
            if key not in NETS: errors.append(f"{L.key}: {p['ref']}.{l['pin']} not in netlist"); continue
            placed.add(key); l["net"] = NETS[key]
            if l["net"] != "NO_CONNECT": add(l["node"], l["net"], f"{p['ref']}.{l['pin']}")
    for g, nets in group.items():
        if len(nets) > 1: errors.append(f"{L.key}: SHORT joins {sorted(nets)}")
    where = {}
    for g, nets in group.items():
        for n in nets: where.setdefault(n, set()).add(g)
    for n, gs in where.items():
        if len(gs) > 1: errors.append(f"{L.key}: OPEN net {n} split into {len(gs)} pieces")
    for key, net in NETS.items():
        if L.kind != "perfboard" and key[0].startswith("J"): continue
        if key[0] in getattr(L, "replaced", []): continue
        if key not in placed: errors.append(f"{L.key}: MISSING {key[0]}.{key[1]} ({net})")
    if L.kind != "perfboard":
        cnt = {}
        for p in L.parts:
            for l in p["leads"]:
                if "half" in l: cnt.setdefault(l["node"], []).append(p["ref"])
        for s, refs in cnt.items():
            if len(refs) < 2 and refs not in (["U1"], ["SW1"]): errors.append(f"{L.key}: DANGLING strip {s} {refs}")
        for p in L.parts:
            if p["kind"] in ("res", "diode"):
                a, b = p["leads"][0]["w"], p["leads"][1]["w"]
                if abs(a[0] - b[0]) > 12: errors.append(f"{L.key}: {p['ref']} spans {abs(a[0] - b[0])} columns")
    nodeNet = {}
    for node in set(parent) | {l["node"] for p in L.parts for l in p["leads"]} | set(L.fixed):
        nets = group.get(find(node))
        if nets: nodeNet[node] = next(iter(nets))
    for p in L.parts:
        if p["kind"] == "wire" and not p.get("net"): p["net"] = nodeNet.get(p["leads"][0]["node"], "?")
    mine = [e for e in errors if e.startswith(L.key)]
    L.verify = {"ok": not mine, "nets": len(where), "pins": len(placed),
                "parts": sum(1 for p in L.parts if p["kind"] != "wire"), "wires": sum(1 for p in L.parts if p["kind"] == "wire"), "errors": mine}
    L.nodeNet = nodeNet

# ------------------------------------------------------------------ build all
errors = []
compact = Layout("compact", T("Compact · 1 breadboard", "精簡 · 1 塊麵包板"), "breadboard",
                 T("Everything on one 63-column breadboard.", "全部放在一塊 63 欄麵包板上。"))
from bb_placer import place_layout
from bb_wire_router import route_layout
define_breadboard(compact, mapper(False), False); errors += place_layout(compact, {"A": 0}); resolve_breadboard(compact, {"A": 0}, errors); compact.boards = [["A", 0]]
errors += route_layout(compact, 18)
from zoned_layout import define_zoned
def _rows(rows): return [{"where": w, "expect": e, "probe": pr} for w, e, pr in rows]
spacious = Layout("zoned", T("Zoned · 2 breadboards", "分區 · 2 塊麵包板"), "breadboard",
                  T("Eight function zones, each built and scope-checked on its own and joined to the next only by a yellow link wire.",
                    "八個功能分區：每區獨立組裝並用示波器檢查，通過後才用黃色區間連線接到下一區。"))
define_zoned(spacious, T, ICPINS, _rows); errors += place_layout(spacious, {"A": 0, "B": 24}); resolve_breadboard(spacious, {"A": 0, "B": 24}, errors); spacious.boards = [["A", 0], ["B", 24]]
errors += route_layout(spacious, 42)
_pd = json.loads(PERF.read_text()); _ra = _pd["routing"]["after"]
_size = f"{_pd['cols']} × {_pd['rows']}"
_stats_en = f"{_ra['jumpers']} jumpers, {_ra['jumper_length_cm']} cm of wire, {_ra['bridge_hops']} solder-bridge hops"
_stats_zh = f"跳線 {_ra['jumpers']} 條、線長 {_ra['jumper_length_cm']} cm、錫橋 {_ra['bridge_hops']} 段"
_roomy = _pd.get("margin", 0)
_rp = list({q["ref"]: q for q in _pd["parts"]}.get("SW2", {}).get("pins", {"1": [0, 0]}).values())
_rxs, _rys = {p_[0] for p_ in _rp}, {p_[1] for p_ in _rp}
_redge = ("T" if _rys == {1} else "B" if _rys == {_pd["rows"]} else "R" if _rxs == {_pd["cols"]} else "L" if _rxs == {1} else "")
_redge_en = {"R": "the right short edge (the row-number end)", "L": "the left short edge (the row-number end)",
             "T": "the top long edge (row 1)", "B": f"the bottom long edge (row {_pd['rows']})"}.get(_redge, "the board edge")
_redge_zh = {"R": "右側短邊（印數字的那一端）", "L": "左側短邊（印數字的那一端）",
             "T": "上方長邊（第 1 列）", "B": f"下方長邊（第 {_pd['rows']} 列）"}.get(_redge, "板邊")
_rled_en = "The red and green LEDs sit on the same long edge, so both face the front when you show it. " if _redge in ("T", "B") else ""
_rled_zh = "紅綠 LED 也在同一條長邊上，展示時兩者都朝正面。" if _redge in ("T", "B") else ""
_sw1 = [p_ for q in _pd["parts"] if q["ref"] == "SW1" for p_ in q["pins"].values()]
_btn_front = _redge in ("T", "B") and bool(_sw1) and (max(p_[1] for p_ in _sw1) <= 5 if _redge == "T" else min(p_[1] for p_ in _sw1) >= _pd["rows"] - 4)
if _btn_front:
    _rled_en += "The RESET button SW1 sits on the same edge right beside the reed switch, and the battery snap J1 is kept well away from both. "
    _rled_zh += "RESET 按鈕 SW1 也在同一條長邊、緊鄰磁簧開關；電池扣 J1 則刻意遠離它們。"
_neat = _pd.get("placement", {}).get("algorithm", "").startswith("row-based")
if _neat:
    _nb = len(_pd["placement"]["bands"]); _bends = _ra.get("bridge_bends")
    _stats_en += f", {_bends} bends in the solder trails"; _stats_zh += f"、錫橋轉角 {_bends} 個"
    _how_en = (f"Neat, regular layout: the parts stand in {_nb} straight rows (row-based simulated annealing). Every IC faces the same way (pin 1 bottom-left, notch left), resistors, diodes and capacitors stand upright or lie flat on a row line, and the wiring was routed with a penalty on every bend, so solder trails run straight along rows and columns. "
               "SW1 and the reed switch are soldered straight into the board, and the red and green LEDs sit side by side in one row. Every jumper is straight (horizontal or vertical); none cross each other or pass over or under a part: ")
    _how_zh = (f"整齊、有規律的排版：零件排成 {_nb} 條筆直的橫排（以列為單位的模擬退火）。所有 IC 方向一致（第 1 腳在左下、缺口朝左），電阻、二極體、電容一律直立或平躺在排線上；佈線時每個轉角都要付出代價，所以錫橋沿著列、欄走直線。"
               "SW1 與磁簧開關直接焊在板上，紅綠 LED 並排在同一列。所有跳線都是水平或垂直的直線，不互相交叉、不跨越也不穿過零件底下：")
else:
    _how_en = "Parts placed by simulated annealing; SW1 and the reed switch are soldered straight into the board, and the red and green LEDs sit side by side in one row. Every jumper is straight (horizontal or vertical); none cross each other or pass over or under a part: "
    _how_zh = "零件以模擬退火擺放，SW1 與磁簧開關直接焊在板上，紅綠 LED 並排在同一列。所有跳線都是水平或垂直的直線，不互相交叉、不跨越也不穿過零件底下："
perf = Layout("perfboard", T("Perfboard · optimized", "洞洞板 · 最佳化"), "perfboard",
              T(f"{_size} " + (f"double-sided green perfboard, roomy layout: at least one empty hole between any two parts. The Y213 reed switch lies along {_redge_en} so the door magnet can reach it. {_rled_en}" if _roomy else "separate-hole perfboard. ") +
                _how_en + _stats_en + ".",
                f"{_size} " + (f"雙面綠色洞洞板，寬鬆排版：任兩個零件之間至少空一孔。Y213 磁簧開關沿{_redge_zh}擺放，門上的磁鐵靠得到。{_rled_zh}" if _roomy else "獨立焊盤洞洞板。") +
                _how_zh + _stats_zh + "。"))
perf.zone_checks = {st["zone"]: st for st in spacious.steps if st["type"] == "check" and st.get("zone") not in (None, "Z1")}
define_perfboard(perf, errors)
layouts = [compact, spacious, perf]
def recolor_wires(L):
    for p in L.parts:
        if p["kind"] != "wire": continue
        net = p.get("net") or next((L.nodeNet.get(l["node"]) for l in p["leads"] if L.nodeNet.get(l["node"])), None)
        p["color"] = solid_color(net, L.key, bool(p.get("link")), p["ref"])
def annotate_checks(L):
    """Each check row says exactly where both meter leads go: 'probe' = red lead (or scope tip), 'black' = black lead
    (or scope ground clip, the nearest GND pad unless the row names one), 'mode' = what the meter is set to."""
    leads = {}
    for p in L.parts:
        if p["kind"] == "wire": continue
        for l in p["leads"]:
            if "w" in l: leads[f"{p['ref']}.{l['pin']}"] = (p, l)
    gnd = [(k, p, l) for k, (p, l) in leads.items() if l.get("net") == "GND" and p["kind"] not in ("reed", "button", "tact4")]
    def pref(l):      # breadboards: the − rail is the easy place for the black lead
        return 0 if L.kind != "breadboard" or str(l.get("node", "")).endswith(("TN", "BN")) else 400
    def board(l): n = str(l.get("node", "")); return n.split(".")[0] if "." in n and not n.startswith("ELVIS") else ""
    def gnd_near(ref):
        _, l0 = leads[ref]; (x0, y0), b0 = l0["w"], board(l0)
        return min(gnd, key=lambda t: ((board(t[2]) != b0) * 1000 + pref(t[2]) + (t[2]["w"][0] - x0) ** 2 + (t[2]["w"][1] - y0) ** 2, t[0]))[0]
    nets = {}
    for k, (p, l) in sorted(leads.items(), key=lambda kv: (kv[1][0]["kind"] != "ic", kv[0])):
        nets.setdefault(l.get("net"), []).append(k)
    def resolve(txt, rows):
        """scope channel text ('U4 pin 3 GRACE_HIGH', 'Q3 collector', 'SENSE', '+9V rail') -> part.pin"""
        m = re.search(r"\b([UQ]\d+) pin (\d+)", txt)
        if m and f"{m[1]}.{m[2]}" in leads: return f"{m[1]}.{m[2]}"
        m = re.search(r"\b(Q\d+) collector", txt)
        if m:
            for k, (p, l) in leads.items():
                if p["ref"] == m[1] and l.get("label") == "C": return k
        for tok in re.findall(r"[+A-Z0-9_]{3,}V?", txt):
            if tok in nets:
                same = [r["probe"] for r in rows if r.get("probe") in leads and leads[r["probe"]][1].get("net") == tok]
                return same[0] if same else nets[tok][0]
        return None
    for st in L.steps:
        if st["type"] != "check": continue
        for r in st["probes"]:
            m = re.search(r"Board ([AB]) \+ rail", r["where"]["en"])
            if not r.get("probe") and m:       # 'Board B + rail (any hole)': show one hole of that rail
                cand = sorted([k for k in nets.get("+9V", []) if str(leads[k][1].get("node", "")).startswith(m[1] + ".") and str(leads[k][1]["node"]).endswith(("TP", "BP"))], key=lambda k: (leads[k][0]["kind"] == "buzzer", k))
                if cand: r["probe"] = cand[0]
            we, ee = r["where"]["en"].lower(), r["expect"]["en"]
            r["mode"] = ("ma" if "dmm on ma" in we else "cont" if "Ω" in ee or "beep" in ee.lower() else
                         "scope" if "hz" in ee.lower() or "square" in ee.lower() else "dcv" if r.get("probe") else None)
            if r["mode"] == "cont" and not r.get("probe") and "reed" in we and "SW2.1" in leads:   # reed alone: across its two legs
                r["probe"], r["black"] = "SW2.1", "SW2.2"
            if not r.get("probe") and r["mode"] != "ma": r["mode"] = None                       # just watch / listen
            if not r.get("probe") or r.get("black") or r["mode"] in (None, "ma"): continue
            if r["probe"] not in leads: continue
            r["black"] = gnd_near(r["probe"])
        modes = {r["mode"] for r in st["probes"] if r.get("mode")}
        for r in st["probes"]:          # a continuity row inside a powered check: say to switch off first
            if r.get("mode") == "cont" and modes - {"cont"}:
                r["where"] = T(r["where"]["en"] + (" (battery unclipped)" if getattr(L, "battery", False) else " (power off)"), r["where"]["zh"] + ("（先拔掉電池）" if getattr(L, "battery", False) else "（先關電源）"))
        for sc in st.get("scopes", []):
            for ch in ("ch0", "ch1"):
                k = resolve(sc.get(ch) or "", st["probes"]) if sc.get(ch) else None
                if k: sc[ch + "p"], sc[ch + "g"] = k, gnd_near(k)
        has_rows = any(r.get("black") for r in st["probes"]); has_sc = any(sc.get("ch0p") for sc in st.get("scopes", []))
        en, zh = [], []
        if st.pop("solder_side", False):
            en.append("Probe on the solder side (press “Solder side” to see it)."); zh.append("在焊接面量測（按「焊接面」查看）。")
        if has_rows:
            pb = L.kind == "perfboard"
            en.append("Each table row names the hole for the red lead and the black lead (black = " + ("a GND pad close by)." if pb else "the nearest − (GND) rail)."))
            zh.append("下表每一列都寫了紅棒、黑棒各碰哪個孔（黑棒碰" + ("附近的 GND 焊點）。" if pb else "最近的 −（GND）電源軌）。"))
        if has_sc: en.append("Where the scope probe tip and its ground clip go is written under each waveform."); zh.append("示波器探棒尖端和接地夾接哪裡，寫在每張波形圖下方。")
        if en and not st["text"]["en"].startswith("Battery NOT") and not st["text"]["en"].startswith("Clip the 9 V"):
            st["text"] = T(st["text"]["en"] + " " + " ".join(en), st["text"]["zh"] + "".join(zh))
        bad = [r["black"] for r in st["probes"] if r.get("black") and r["black"] not in leads]
        if bad: errors.append(f"{L.key}: check '{st['title']['en']}' black lead on unknown pin {bad}")
for L in layouts:
    verify(L, errors)
    recolor_wires(L)
    annotate_checks(L)
    bad = [p["ref"] for p in L.parts if p["kind"] == "wire" and p.get("color") not in WIRE_COLORS]
    if bad: errors.append(f"{L.key}: wire colour not in {WIRE_COLORS}: {bad[:5]}")
    for i, s in enumerate(L.steps, 1): s["n"] = i

print(json.dumps({L.key: {k: L.verify[k] for k in ("ok", "nets", "pins", "parts", "wires")} | {"steps": len(L.steps)} for L in layouts}, indent=1))
for e in errors: print("ERROR", e)

def pack(L):
    d = {"key": L.key, "name": L.name, "desc": L.desc, "kind": L.kind, "steps": L.steps, "parts": L.parts,
         "verify": L.verify, "nodeNet": L.nodeNet, "holes": L.holes}
    d["zones"] = getattr(L, "zones", [])
    if L.kind == "breadboard": d["boards"] = L.boards; d["elvis"] = ELVIS_BB
    else: d["grid"] = L.grid; d["elvis"] = {} if getattr(L, "battery", False) else ELVIS_PB; d["pbStyle"] = getattr(L, "pbStyle", None)
    for p in d["parts"]:
        for l in p["leads"]:
            for k in ("loc", "half", "board", "rail", "col", "row"): l.pop(k, None)
    return d
data = {"layouts": [pack(L) for L in layouts]}
from sch_render import render as render_sch          # KiCad schematic drawn for the web viewer, nets named from the netlist
_sch = render_sch(ROOT / "Door_Security_Alarm.kicad_sch", PIN_NET)
errors += [f"schematic: {e}" for e in _sch["problems"]]
data["schematic"] = {"svg": _sch["svg"], "viewBox": _sch["viewBox"], "stats": _sch["stats"]}
print("schematic:", _sch["stats"])
if not ONLY: (HERE / "elvis_layout.json").write_text(json.dumps(data, ensure_ascii=False))
for tpl, outname in (((HERE / "elvis_template.html", ONLY),) if ONLY else
                     ((HERE / "elvis_template.html", "Door_Alarm_ELVIS_3D.html"),                  # bench-instrument design (v3)
                      (HERE / "elvis_template_classic.html", "Door_Alarm_ELVIS_3D_classic.html"))):  # previous dark design
  if tpl.exists() and not errors:
      body = tpl.read_text().replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
      body = body.replace("/*__THREE__*/", (HERE / "vendor" / "three.min.js").read_text())
      body = body.replace("/*__ORBIT__*/", (HERE / "vendor" / "OrbitControls.js").read_text())
      title, rest = body.split("\n", 1)
      if os.environ.get("PAGE_TAG"): title = title.replace("</title>", f" · {os.environ['PAGE_TAG']}</title>")
      html = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
              '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
              '<meta name="apple-mobile-web-app-capable" content="yes">\n<meta name="mobile-web-app-capable" content="yes">\n'
              '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n'
              '<meta name="apple-mobile-web-app-title" content="門警報">\n<meta name="theme-color" content="#a4561f">\n'
              '<link rel="apple-touch-icon" href="apple-touch-icon.png">\n<link rel="manifest" href="manifest.webmanifest">\n'
              + title + "\n</head>\n<body>\n" + rest + "\n</body>\n</html>\n")
      assert "https://" not in html, "external URL left in page"
      (HERE / outname).write_text(html)
if not ONLY and not errors:                       # keep the circuit animation's perfboard in step with the build guide
    try:
        sys.path.insert(0, str(HERE / "circuit_lab" / "tools")); from export_board import export as export_board
        print("circuit_lab board.js: %d parts, %d wires" % export_board(data))
    except Exception as e: print("circuit_lab board export skipped:", e)
sys.exit(1 if errors else 0)
