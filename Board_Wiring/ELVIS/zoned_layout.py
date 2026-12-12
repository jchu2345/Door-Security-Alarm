"""Zoned two-breadboard layout: every function block is its own zone, joined only by link wires.

Board A (top) carries the signal chain Z1 power -> Z2 door sensor -> Z3 grace timer -> Z4 gates -> Z5 latch;
Board B (bottom) carries the outputs Z6 LEDs, Z7 beep oscillator, Z8 buzzer driver. Each zone is built,
then checked with the ELVIS scope, and only then linked to the next zone, so a fault is always local.
Imported by build_elvis.py (which supplies T, the Layout class, ICPINS and the check helpers).
"""
import math

ZONES = [  # id, board, first col, last col, colour, name
    ("Z1", "A", 1, 6, "#d64545", ("Z1 · Power", "Z1 · 電源")),
    ("Z2", "A", 7, 15, "#2f8fd8", ("Z2 · Door sensor (Y213 reed)", "Z2 · 門感測（Y213 磁簧）")),
    ("Z3", "A", 16, 28, "#e0a020", ("Z3 · Grace timer U4", "Z3 · 寬限計時 U4")),
    ("Z4", "A", 29, 39, "#7a55d0", ("Z4 · Logic gates U3", "Z4 · 邏輯閘 U3")),
    ("Z5", "A", 43, 50, "#1c9c78", ("Z5 · Latch U1", "Z5 · 鎖存器 U1")),
    ("Z6", "B", 3, 14, "#d0508a", ("Z6 · Status LEDs", "Z6 · 狀態 LED")),
    ("Z7", "B", 19, 29, "#2aa3b8", ("Z7 · Beep oscillator U2", "Z7 · 嗶聲振盪 U2")),
    ("Z8", "B", 34, 39, "#8a7a2a", ("Z8 · Buzzer driver", "Z8 · 蜂鳴器驅動")),
]

def rc_rise(v, tau_div, t0, n=40, span=10):
    pts = [[0, 0.09], [t0, 0.09]]
    for i in range(1, n + 1):
        t = t0 + (span - t0) * i / n
        pts.append([round(t, 3), round(v * (1 - math.exp(-(t - t0) / tau_div)), 3)])
    return pts

def square(v, segs):
    """segs: list of (t_start, level 0/1) -> step trace in divisions."""
    pts = []
    for i, (t, lv) in enumerate(segs):
        y = v if lv else 0.05
        if pts: pts.append([t, pts[-1][1]])
        pts.append([t, y])
    pts.append([10, pts[-1][1]])
    return pts

def define_zoned(L, T, ICPINS, check_rows):
    zname = {z[0]: T(*z[5]) for z in ZONES}
    L.zones = [{"id": z, "board": b, "c0": c0, "c1": c1, "color": col, "name": T(*nm)} for z, b, c0, c1, col, nm in ZONES]
    cur = {"z": None}
    def zone(zid, text, inputs, outputs):
        cur["z"] = zid
        L.steps.append({"type": "stage", "zone": zid, "title": zname[zid], "text": text, "io": {"in": inputs, "out": outputs}})
    def P(ref, kind, leads, **kw):
        p = L.part(ref, kind, leads, **kw); p["zone"] = cur["z"]; L.steps[-1]["zone"] = cur["z"]; return p
    def Wr(a, b, color=None, text=None):
        p = L.wire(a, b, color, text); p["zone"] = cur["z"]; L.steps[-1]["zone"] = cur["z"]; return p
    def LINK(a, b, frm, to, sig):
        p = L.wire(a, b, "yellow", T(f"Zone link {frm} → {to}: {sig}. Connect it only after {frm} passed its check.",
                                      f"區間連線 {frm} → {to}：{sig}。{frm} 檢查通過後才接上。"))
        p["zone"] = cur["z"]; p["link"] = [frm, to]; L.steps[-1]["zone"] = cur["z"]; return p
    def ic(ref, board, col, n):
        half = n // 2
        return [(str(k), ICPINS[ref][k - 1], f"{board}|B{col + k - 1}f" if k <= half else f"{board}|T{col + (n - k)}e") for k in range(1, n + 1)]
    def SCOPE(title, text, rows, scopes, fixes):
        s = {"type": "check", "zone": cur["z"], "title": title, "text": text, "probes": check_rows(rows), "scopes": scopes, "fixes": fixes}
        L.steps.append(s)
    TIE = T("Joins two rails of the same polarity.", "連接兩條同極性的電源軌。")

    L.stage(T("0 · Prepare the ELVIS II+ and scope", "0 · 準備 ELVIS II+ 與示波器"),
            T("Power switch OFF while inserting parts. Variable Power Supplies: SUPPLY+ = 9.00 V. Two full breadboards: Board A (signal chain) above Board B (outputs), column 1 on the left. "
              "Oscilloscope: NI ELVISmx → Oscilloscope, probes on the SCOPE CH 0 / CH 1 BNC inputs, probe ground clips on a − rail, DC coupling. For slow events (seconds) use Acquisition Mode = Run Once with an edge trigger. "
              "Work zone by zone: build a zone, run its check, and only then add the yellow link wire to the next zone.",
              "插零件時關閉電源。Variable Power Supplies：SUPPLY+ = 9.00 V。使用兩塊完整麵包板：A 板（訊號鏈）在上、B 板（輸出）在下，第 1 欄在左。"
              "示波器：NI ELVISmx → Oscilloscope，探棒接 SCOPE CH 0／CH 1 BNC，探棒接地夾夾在 − 電源軌，DC 耦合。慢速事件（秒級）請用 Acquisition Mode = Run Once 並設定邊緣觸發。"
              "請一區一區做：完成一區、做完該區檢查，再接上通往下一區的黃色區間連線。"))
    L.steps[-1]["zone"] = None

    # ---------------- Z1 power (Board A cols 1-6) + rail bridges
    zone("Z1", T("ELVIS SUPPLY+ enters through reverse-protection diode D1; all + rails and all − rails are joined, on both boards.",
                 "ELVIS SUPPLY+ 經反接保護二極體 D1 進入；兩塊板的所有 + 電源軌互連、所有 − 電源軌互連。"), [], ["+9V", "GND"])
    for a, b, c in [("A|TP:2", "A|BP:2", "red"), ("A|TN:3", "A|BN:3", "black"), ("A|TP:62", "A|BP:62", "red"), ("A|TN:63", "A|BN:63", "black"),
                    ("A|BP:4", "B|TP:4", "red"), ("A|BN:5", "B|TN:5", "black"),
                    ("B|TP:2", "B|BP:2", "red"), ("B|TN:3", "B|BN:3", "black"), ("B|TP:62", "B|BP:62", "red"), ("B|TN:63", "B|BN:63", "black")]:
        Wr(a, b, c, TIE if a[0] == b[0] else T("Carries +9V / GND from Board A down to Board B.", "把 +9V／GND 從 A 板送到 B 板。"))
    Wr("ELVIS:GROUND", "A|TN:1", "black", T("ELVIS GROUND to the − rail.", "ELVIS GROUND 接 − 電源軌。"))
    Wr("ELVIS:SUPPLY+", "A|T2", "orange", T("ELVIS SUPPLY+ to the VIN strip (before D1).", "ELVIS SUPPLY+ 接 VIN（D1 之前）。"))
    P("D1", "diode", [("2", "A", "A|T2"), ("1", "K", "A|TP:6!")], dtype="schottky")   # flat diagonal, in clear view
    P("C6", "ecap", [("1", "+", "A|TP:9!"), ("2", "−", "A|TN:9!")], dia=6.3)
    P("C11", "ccap", [("1", "", "A|TP:11!"), ("2", "", "A|TN:11!")])
    SCOPE(T("Z1 check · Supply", "Z1 檢查 · 電源"), T("Power on. DMM (DC V) and scope CH0 on the + rail.", "開啟電源。三用電表（直流電壓）與示波器 CH0 量 + 電源軌。"),
          [(T("Board A + rail", "A 板 + 電源軌"), T("8.6–8.8 V", "8.6–8.8 V"), "C6.1"),
           (T("Board B + rail (any hole)", "B 板 + 電源軌（任一孔）"), T("same as Board A", "與 A 板相同"), None)],
          [{"ch0": "+9V rail", "vdiv": 5, "tdiv": "10 ms/div", "trig": "Auto", "traces": [{"ch": 0, "pts": [[0, 8.7], [10, 8.7]]}],
            "note": T("Flat line at 8.7 V, ripple well under 0.1 V.", "8.7 V 平直線，漣波遠小於 0.1 V。")}],
          [T("0 V: PROTOTYPING BOARD POWER off, or D1 reversed (band must face the + rail).", "0 V：原型板電源未開，或 D1 接反（色環要朝 + 電源軌）。"),
           T("Board B dead: check the two power wires (red and black) from Board A to Board B.", "B 板沒電：檢查 A 板到 B 板的兩條跨板電源線（紅、黑）。")])

    # ---------------- Z2 door sensor (A cols 9-13)
    zone("Z2", T("Y213 reed switch (normally open, glass tube 2 × 14 mm) to GND, with a 100k pull-up and 1k series resistor, filtered by C1. The reed lies flat across the top half of columns 7–15; hold the magnet over it to simulate a closed door. Output: SENSE on strip A·12 (bottom). Bend the reed leads with pliers at least 3 mm away from the glass, never at the glass.",
                 "Y213 磁簧開關（常開、玻璃管 2 × 14 mm）接地，搭配 100k 上拉與 1k 串聯電阻，由 C1 濾波。磁簧平放在 A 板第 7–15 欄上半；把磁鐵放在上方即模擬門關上。輸出：SENSE 在 A 板第 12 欄（下半）。彎腳時用尖嘴鉗夾住、離玻璃至少 3 mm，不可在玻璃根部彎折。"), ["+9V"], ["SENSE"])
    P("R2", "res", [("1", "", "A|B9"), ("2", "", "A|B12")])
    P("R1", "res", [("1", "", "A|BP:12"), ("2", "", "A|B12")])
    P("C1", "ccap", [("1", "", "A|B12"), ("2", "", "A|BN:13")])
    P("SW2", "reed", [("1", "", "A|T7"), ("2", "", "A|T15")], value="Y213")
    Wr("A|T7", "A|B9", "blue", T("Reed lead (column 7 top) to REED_WIRE (strip A·9 bottom).", "磁簧一端（第 7 欄上半）接 REED_WIRE（A 板第 9 欄下半）。"))
    Wr("A|T15", "A|TN:15", "black", T("Reed other lead (column 15 top) to the − rail.", "磁簧另一端（第 15 欄上半）接 − 電源軌。"))
    SCOPE(T("Z2 check · SENSE", "Z2 檢查 · SENSE"), T("Scope CH0 on SENSE. Trigger CH0 rising at 2 V, Run Once, then lift the magnet off the reed.",
                                                        "示波器 CH0 量 SENSE。CH0 上升緣 2 V 觸發、Run Once，然後把磁鐵從磁簧上移開。"),
          [(T("Magnet on the reed (door closed)", "磁鐵在磁簧上（門關）"), T("≈ 0.09 V", "≈ 0.09 V"), "R1.2"), (T("Magnet away (door open)", "磁鐵移開（門開）"), T("≈ 8.7 V", "≈ 8.7 V"), "R1.2"),
           (T("Reed alone, DMM Ω, magnet on / off", "單獨量磁簧電阻，磁鐵靠近／移開"), T("≈ 0 Ω / open", "≈ 0 Ω／不通"), None)],
          [{"ch0": "SENSE", "vdiv": 2, "tdiv": "5 ms/div", "trig": "CH0 ↑ 2 V", "traces": [{"ch": 0, "pts": rc_rise(8.7, 2.0, 1.0)}],
            "note": T("RC rise: about 5.5 V at 10 ms (2 div after the edge), flat 8.7 V by 50 ms. Putting the magnet back drops it to 0 V in under 1 ms.",
                      "RC 上升：觸發後 10 ms（2 格）約 5.5 V，50 ms 內到 8.7 V 平穩。磁鐵放回時 1 ms 內掉到 0 V。")}],
          [T("Always 8.7 V: magnet too weak or too far (move it along the glass, reed closes best over its middle), or the blue / black reed wires not in place.", "一直 8.7 V：磁鐵太弱或太遠（沿玻璃移動，磁鐵在磁簧中段最容易吸合），或藍／黑兩條磁簧線沒接好。"),
           T("Always ≈ 0 V: reed stuck closed (cracked glass or welded contacts: check Ω with no magnet), R1 not on the + rail, or C1 shorted.", "一直約 0 V：磁簧卡在導通（玻璃裂或接點黏住：無磁鐵時量電阻），R1 沒接 + 電源軌，或 C1 短路。"),
           T("Rises in a step instead of a curve: C1 missing.", "直接跳升而不是曲線：少了 C1。")])

    # ---------------- Z3 grace timer (A cols 16-24)
    zone("Z3", T("NE555 one-shot. Holding RESET keeps its output high; releasing starts ≈ 3.1 s. Output: GRACE_HIGH on U4 pin 3. Pre-set RV1 pin 1 to pin 2 to ≈ 80 kΩ before inserting it. The 12 mm RESET switch sits on the board at columns 26–28.",
                 "NE555 單穩態。按住 RESET 時輸出為高；放開後維持約 3.1 秒。輸出：U4 第 3 腳 GRACE_HIGH。插入前先把 RV1 第 1 到第 2 腳調到約 80 kΩ。12 mm RESET 按鈕直接插在第 26–28 欄。"), ["+9V"], ["GRACE_HIGH"])
    P("U4", "ic", ic("U4", "A", 21, 8), npins=8)
    Wr("A|T21", "A|TP:21", "red"); Wr("A|B24", "A|BP:24", "red"); Wr("A|B21", "A|BN:21", "black")
    P("C12", "ccap", [("1", "", "A|T24"), ("2", "", "A|TN:24")])
    P("R18", "res", [("1", "", "A|TP:16"), ("2", "", "A|T16")])
    P("RV1", "pot", [("1", "1", "A|T16"), ("2", "2", "A|T17"), ("3", "3", "A|T18")])
    Wr("A|T17", "A|T18", "yellow"); Wr("A|T18", "A|T22", "yellow"); Wr("A|T22", "A|T23", "yellow")
    P("C10", "ecap", [("1", "+", "A|T23"), ("2", "−", "A|TN:23")], dia=5)
    P("D7", "diode", [("2", "A", "A|T18"), ("1", "K", "A|B18")], dtype="signal")
    P("R5", "res", [("1", "", "A|B22"), ("2", "", "A|BP:22")])
    P("R19", "res", [("1", "", "A|B22"), ("2", "", "A|B18")])
    # 12 mm 4-pin tactile switch straddling the channel (pins 12.5 mm = rows c/f, 5 mm = 2 columns).
    # Pin "1"/"1b" and "2"/"2b" are the internally common pairs; the wiring uses the DIAGONAL pins
    # (bottom-left -> GND, top-right -> BUTTON_N), which is correct whichever pairs are common.
    P("SW1", "tact4", [("1", "G", "A|B26f"), ("1b", "g", "A|T26c"), ("2", "S", "A|T28c"), ("2b", "s", "A|B28f")], common=[["1", "1b"], ["2", "2b"]])
    Wr("A|B26", "A|BN:26", "black", T("SW1 bottom-left pin (column 26, bottom) to the − rail.", "SW1 左下腳（第 26 欄下半）接 − 電源軌。"))
    Wr("A|T28", "A|B22", "white", T("SW1 top-right pin (column 28, top) to U4 pin 2 (BUTTON_N), diagonal to the GND pin.", "SW1 右上腳（第 28 欄上半）接 U4 第 2 腳（BUTTON_N），與接地腳成對角。"))
    SCOPE(T("Z3 check · Grace timer + calibration", "Z3 檢查 · 寬限計時與校準"),
          T("CH0 on U4 pin 3 (GRACE_HIGH), CH1 on U4 pin 2 (button). Trigger CH1 falling, Run Once, press RESET for about 1 s, release. Turn RV1 until CH0 stays high ≈ 3.1 s after CH1 goes back up.",
            "CH0 量 U4 第 3 腳（GRACE_HIGH），CH1 量 U4 第 2 腳（按鈕）。CH1 下降緣觸發、Run Once，按住 RESET 約 1 秒後放開。調整 RV1，讓 CH1 回到高電位後 CH0 再維持約 3.1 秒。"),
          [(T("GRACE_HIGH idle", "GRACE_HIGH 平時"), T("≈ 0 V", "≈ 0 V"), "U4.3"), (T("GRACE_HIGH while held", "按住時 GRACE_HIGH"), T("≈ 7.5–8 V", "≈ 7.5–8 V"), "U4.3")],
          [{"ch0": "U4 pin 3 GRACE_HIGH", "ch1": "U4 pin 2 BUTTON_N", "vdiv": 5, "tdiv": "1 s/div", "trig": "CH1 ↓",
            "traces": [{"ch": 0, "pts": square(7.7, [(0, 0), (1, 1), (5.1, 0)])}, {"ch": 1, "pts": square(8.7, [(0, 1), (1, 0), (2, 1)])}],
            "note": T("CH1 low while pressed (1 s). CH0 goes high at the press and falls 3.1 s (3.1 div) after release.",
                      "按下時 CH1 為低（1 秒）。CH0 在按下時變高，放開後 3.1 秒（3.1 格）才變低。")}],
          [T("CH0 never high: U4 notch reversed, pin 8 / pin 4 not on + rail, or button not reaching − rail.", "CH0 一直不高：U4 方向反、第 8／4 腳沒接 + 電源軌，或按鈕沒接到 − 電源軌。"),
           T("Stays high forever: C10 reversed or RV1 wiper link (pins 2–3) missing.", "一直維持高：C10 接反，或 RV1 第 2–3 腳的短接線沒接。"),
           T("Ends immediately on release: D7 reversed (band must point to pin 2 side / column 18 bottom).", "放開立刻結束：D7 接反（色環要朝第 18 欄下半）。"),
           T("CH1 never goes low: the two SW1 wires are not on diagonal pins, or the switch legs are not fully seated.", "CH1 不會變低：SW1 的兩條線不在對角腳，或按鈕腳沒插到底。"),
           T("CH1 always low: SW1 wires on two pins of the same internal pair; move one wire to the diagonal pin.", "CH1 一直為低：兩條線接在同一組內部相連的腳，請把其中一條改到對角腳。")])

    # ---------------- Z4 gates (A cols 29-39)
    zone("Z4", T("CD4093: door-open detect, set filter, reset inverter and reset filter. Inputs: SENSE (from Z2) and GRACE_HIGH (from Z3). Outputs: SET_ALARM (U3 pin 4) and RESET_ACTIVE (U3 pin 11).",
                 "CD4093：開門偵測、觸發濾波、重置反相與重置濾波。輸入：SENSE（來自 Z2）與 GRACE_HIGH（來自 Z3）。輸出：SET_ALARM（U3 第 4 腳）與 RESET_ACTIVE（U3 第 11 腳）。"),
         ["SENSE", "GRACE_HIGH"], ["SET_ALARM", "RESET_ACTIVE"])
    P("U3", "ic", ic("U3", "A", 30, 14), npins=14)
    Wr("A|T30", "A|TP:30", "red"); Wr("A|B36", "A|BN:36", "black")
    P("C9", "ccap", [("1", "", "A|T30"), ("2", "", "A|TN:32")])
    Wr("A|T35", "A|T36", "white"); Wr("A|T34", "A|B31", "blue"); Wr("A|T31", "A|T32", "green")
    P("R6", "res", [("1", "", "A|T34"), ("2", "", "A|T32")])
    P("D3", "diode", [("2", "A", "A|T34"), ("1", "K", "A|T39")], dtype="signal")
    P("R7", "res", [("1", "", "A|T39"), ("2", "", "A|T32")])
    P("C3", "ccap", [("1", "", "A|T31"), ("2", "", "A|TN:34")])
    Wr("A|B34", "A|B35", "green")
    P("R3", "res", [("1", "", "A|B32"), ("2", "", "A|B34")])
    P("D2", "diode", [("2", "A", "A|B32"), ("1", "K", "A|B39")], dtype="signal")
    P("R4", "res", [("1", "", "A|B39"), ("2", "", "A|B35")])
    P("C2", "ccap", [("1", "", "A|B35"), ("2", "", "A|BN:35")])
    LINK("A|B12", "A|B30", "Z2", "Z4", "SENSE")
    LINK("A|B23", "A|T35", "Z3", "Z4", "GRACE_HIGH")
    SCOPE(T("Z4 check · Gate outputs", "Z4 檢查 · 邏輯閘輸出"),
          T("Wait 4 s after any RESET press. Plot 1: CH0 SENSE, CH1 SET_ALARM, trigger CH0 rising, open the door. Plot 2: CH0 button, CH1 RESET_ACTIVE, trigger CH0 falling, press and release RESET.",
            "任何 RESET 操作後先等 4 秒。圖一：CH0 SENSE、CH1 SET_ALARM，CH0 上升緣觸發，打開門。圖二：CH0 按鈕、CH1 RESET_ACTIVE，CH0 下降緣觸發，按下再放開 RESET。"),
          [(T("SET_ALARM, door closed", "SET_ALARM，門關"), T("≈ 0 V", "≈ 0 V"), "U3.4"), (T("SET_ALARM, door open", "SET_ALARM，門開"), T("≈ 8.7 V", "≈ 8.7 V"), "U3.4"),
           (T("RESET_ACTIVE, idle", "RESET_ACTIVE，平時"), T("≈ 0 V", "≈ 0 V"), "U3.11")],
          [{"ch0": "SENSE (U3 pin 1)", "ch1": "SET_ALARM (U3 pin 4)", "vdiv": 5, "tdiv": "5 ms/div", "trig": "CH0 ↑",
            "traces": [{"ch": 0, "pts": rc_rise(8.7, 2.0, 1.0)}, {"ch": 1, "pts": square(8.7, [(0, 0), (4.7, 1)])}],
            "note": T("SET_ALARM jumps high about 18 ms (3.7 div) after the door opens: that is the door filter working.", "門打開後約 18 ms（3.7 格）SET_ALARM 跳高：這是開門濾波在作用。")},
           {"ch0": "Button (U4 pin 2)", "ch1": "RESET_ACTIVE (U3 pin 11)", "vdiv": 5, "tdiv": "1 s/div", "trig": "CH0 ↓",
            "traces": [{"ch": 0, "pts": square(8.7, [(0, 1), (1, 0), (2, 1)])}, {"ch": 1, "pts": square(8.7, [(0, 0), (1.01, 1), (5.1, 0)])}],
            "note": T("RESET_ACTIVE is high while held and ≈ 3.1 s after release.", "按住期間及放開後約 3.1 秒，RESET_ACTIVE 為高。")}],
          [T("SET_ALARM never rises: yellow SENSE link missing, or R3/D2/R4/C2 in wrong strips.", "SET_ALARM 不會升高：SENSE 黃色連線沒接，或 R3／D2／R4／C2 插錯排。"),
           T("SET_ALARM rises with no delay: C2 missing. RESET_ACTIVE never rises: GRACE_HIGH link missing.", "SET_ALARM 沒有延遲：少了 C2。RESET_ACTIVE 不升高：GRACE_HIGH 連線沒接。"),
           T("Everything stuck: U3 pin 14 / pin 7 power wires.", "全部不動：檢查 U3 第 14／7 腳電源線。")])

    # ---------------- Z5 latch (A cols 43-50)
    zone("Z5", T("CD4013 set/reset latch. Inputs: SET_ALARM and RESET_ACTIVE (from Z4). Outputs: ALARM_ACTIVE (U1 pin 1) and NORMAL (U1 pin 2).",
                 "CD4013 設定／重置鎖存器。輸入：SET_ALARM 與 RESET_ACTIVE（來自 Z4）。輸出：ALARM_ACTIVE（U1 第 1 腳）與 NORMAL（U1 第 2 腳）。"),
         ["SET_ALARM", "RESET_ACTIVE"], ["ALARM_ACTIVE", "NORMAL"])
    P("U1", "ic", ic("U1", "A", 44, 14), npins=14)
    Wr("A|T44", "A|TP:44", "red")
    P("C7", "ccap", [("1", "", "A|T44"), ("2", "", "A|TN:45")])
    for a, b in [("A|B50", "A|BN:50"), ("A|B46", "A|BN:46"), ("A|B48", "A|BN:48"), ("A|T50", "A|TN:50"), ("A|T49", "A|TN:49"), ("A|T47", "A|TN:47")]: Wr(a, b, "black")
    Wr("A|T48", "A|TP:48", "red")
    LINK("A|B33", "A|B49", "Z4", "Z5", "SET_ALARM")
    LINK("A|T33", "A|B47", "Z4", "Z5", "RESET_ACTIVE")
    SCOPE(T("Z5 check · Latch", "Z5 檢查 · 鎖存器"),
          T("Startup: door closed, press and release RESET, wait 4 s. CH0 on SET_ALARM, CH1 on Q (U1 pin 1), trigger CH0 rising, 100 ms/div. Open the door for about half a second and close it again.",
            "開機程序：門關上，按一下 RESET，等 4 秒。CH0 量 SET_ALARM、CH1 量 Q（U1 第 1 腳），CH0 上升緣觸發，100 ms/div。開門約半秒再關上。"),
          [(T("Q, normal", "Q，正常"), T("≈ 0 V", "≈ 0 V"), "U1.1"), (T("Q̅ (NORMAL), normal", "Q̅（NORMAL），正常"), T("≈ 8.7 V", "≈ 8.7 V"), "U1.2"),
           (T("Press RESET afterwards", "之後按 RESET"), T("Q back to 0 V", "Q 回到 0 V"), "U1.1")],
          [{"ch0": "SET_ALARM (U1 pin 6)", "ch1": "Q (U1 pin 1)", "vdiv": 5, "tdiv": "100 ms/div", "trig": "CH0 ↑",
            "traces": [{"ch": 0, "pts": square(8.7, [(0, 0), (1, 1), (6, 0)])}, {"ch": 1, "pts": square(8.7, [(0, 0), (1.01, 1)])}],
            "note": T("Q follows the first SET edge and stays high after SET goes away: the alarm is latched.", "Q 跟著第一個 SET 上升，SET 消失後仍維持高：警報已鎖住。")}],
          [T("Q never goes high: SET_ALARM link into pin 6 missing, or pin 4 (R) stuck high.", "Q 不會變高：接到第 6 腳的 SET_ALARM 連線沒接，或第 4 腳（R）一直為高。"),
           T("Q drops when the door closes: pin 4 / pin 6 links swapped.", "關門時 Q 掉下來：第 4／6 腳連線接反。"),
           T("Both Q and Q̅ high: S and R high together; re-check Z4 plot 2.", "Q 與 Q̅ 同時為高：S、R 同時為高，請重看 Z4 圖二。")])

    # ---------------- Z6 LEDs (B cols 3-14)
    zone("Z6", T("Q1 drives the red ALARM LED from ALARM_ACTIVE, Q2 the green NORMAL LED from NORMAL. Both inputs arrive on their own strips (B·3 and B·10).",
                 "Q1 由 ALARM_ACTIVE 驅動紅色警報 LED，Q2 由 NORMAL 驅動綠色正常 LED。兩個輸入各有自己的排（B 板第 3 與第 10 欄）。"), ["ALARM_ACTIVE", "NORMAL"], [])
    P("Q1", "npn", [("1", "E", "B|B5"), ("2", "B", "B|B6"), ("3", "C", "B|B7")])
    Wr("B|B5", "B|BN:5", "black")
    P("R8", "res", [("1", "", "B|B3"), ("2", "", "B|B6")])
    P("D5", "led", [("1", "K", "B|B7"), ("2", "A", "B|B8")], color="red")
    P("R13", "res", [("1", "", "B|BP:8"), ("2", "", "B|B8")])
    P("Q2", "npn", [("1", "E", "B|B11"), ("2", "B", "B|B12"), ("3", "C", "B|B13")])
    Wr("B|B11", "B|BN:11", "black")
    P("R15", "res", [("1", "", "B|B10"), ("2", "", "B|B12")])
    P("D6", "led", [("1", "K", "B|B13"), ("2", "A", "B|B14")], color="green")
    P("R14", "res", [("1", "", "B|BP:14"), ("2", "", "B|B14")])
    LINK("A|B44", "B|B3", "Z5", "Z6", "ALARM_ACTIVE")
    LINK("A|B45", "B|B10", "Z5", "Z6", "NORMAL")
    SCOPE(T("Z6 check · LEDs", "Z6 檢查 · LED"), T("Repeat the startup sequence. DMM on the LED collectors if a LED stays dark.", "重做開機程序。LED 不亮時用三用電表量集極。"),
          [(T("Normal", "正常"), T("green on, red off", "綠燈亮、紅燈滅"), None),
           (T("Door opened", "開門"), T("red on, green off (stays after closing)", "紅燈亮、綠燈滅（關門後仍亮）"), None),
           (T("Q1 collector with red on", "紅燈亮時 Q1 集極"), T("< 0.3 V", "< 0.3 V"), "Q1.3")], [],
          [T("LED never lights: LED reversed (long leg to the resistor side) or transistor E/C swapped.", "LED 不亮：LED 接反（長腳接電阻那側）或電晶體 E／C 接反。"),
           T("Wrong LED lights: the two yellow links into B·3 / B·10 swapped.", "亮錯燈：接到 B·3／B·10 的兩條黃色連線接反。")])

    # ---------------- Z7 oscillator (B cols 19-29)
    zone("Z7", T("Q4 holds the NE555 U2 in reset while NORMAL is high; when the alarm latches, U2 oscillates at ≈ 1.9 Hz. Input: NORMAL on strip B·19. Output: U2 pin 3.",
                 "NORMAL 為高時 Q4 讓 NE555 U2 保持重置；警報鎖住後 U2 以約 1.9 Hz 振盪。輸入：B 板第 19 欄的 NORMAL。輸出：U2 第 3 腳。"), ["NORMAL"], ["BUZZER_DRIVE"])
    P("Q4", "npn", [("1", "E", "B|B21"), ("2", "B", "B|B22"), ("3", "C", "B|B23")])
    Wr("B|B21", "B|BN:21", "black")
    P("R16", "res", [("1", "", "B|B19"), ("2", "", "B|B22")])
    P("R17", "res", [("1", "", "B|BP:23"), ("2", "", "B|B23")])
    P("U2", "ic", ic("U2", "B", 26, 8), npins=8)
    Wr("B|T26", "B|TP:26", "red"); Wr("B|B26", "B|BN:26", "black")
    P("C8", "ccap", [("1", "", "B|T26"), ("2", "", "B|TN:25")])
    P("R9", "res", [("1", "", "B|TP:27"), ("2", "", "B|T27")])
    P("R10", "res", [("1", "", "B|T27"), ("2", "", "B|T28")])
    Wr("B|B27", "B|T28", "yellow")
    P("C4", "ecap", [("1", "+", "B|T28"), ("2", "−", "B|TN:28")], dia=5)
    P("C5", "ccap", [("1", "", "B|T29"), ("2", "", "B|TN:29")])
    Wr("B|B23", "B|B29", "orange")
    LINK("A|B45", "B|B19", "Z5", "Z7", "NORMAL")
    first = 1 + 2.36
    segs = [(0, 0), (1, 1)]; t = first; lv = 0
    while t < 10:
        segs.append((round(t, 2), lv)); t += 1.15 if lv == 0 else 1.5; lv ^= 1
    SCOPE(T("Z7 check · Oscillator", "Z7 檢查 · 振盪器"),
          T("CH0 on U2 pin 4 (enable), CH1 on U2 pin 3, 200 ms/div, trigger CH0 rising. Do the startup sequence, then open the door.",
            "CH0 量 U2 第 4 腳（致能）、CH1 量 U2 第 3 腳，200 ms/div，CH0 上升緣觸發。先做開機程序，再打開門。"),
          [(T("U2 pin 4, normal", "U2 第 4 腳，正常"), T("< 0.3 V (held in reset)", "< 0.3 V（保持重置）"), "U2.4"),
           (T("U2 pin 3, alarm", "U2 第 3 腳，警報"), T("square wave ≈ 1.9 Hz", "約 1.9 Hz 方波"), "U2.3")],
          [{"ch0": "U2 pin 4 enable", "ch1": "U2 pin 3 out", "vdiv": 5, "tdiv": "200 ms/div", "trig": "CH0 ↑",
            "traces": [{"ch": 0, "pts": square(8.7, [(0, 0), (1, 1)])}, {"ch": 1, "pts": square(7.7, segs)}],
            "note": T("First high pulse is longer (≈ 0.47 s, C4 charging from 0 V), then 0.23 s low / 0.30 s high repeating.", "第一個高脈波較長（約 0.47 秒，C4 從 0 V 充電），之後低 0.23 秒／高 0.30 秒重複。")}],
          [T("Pin 4 never rises in alarm: Q4 E/C swapped or NORMAL link into B·19 missing.", "警報時第 4 腳不升高：Q4 E／C 接反或 B·19 的 NORMAL 連線沒接。"),
           T("Pin 4 high but no oscillation: pin 2 ↔ pin 6 wire or C4 polarity.", "第 4 腳為高但不振盪：第 2 ↔ 6 腳跳線或 C4 極性。"),
           T("Wrong rate: R9 / R10 swapped or wrong value (10k / 33k).", "頻率不對：R9／R10 對調或阻值錯（10k／33k）。")])

    # ---------------- Z8 buzzer (B cols 34-39)
    zone("Z8", T("Q3 switches the active buzzer from U2 pin 3; D4 clamps the buzzer's spike. Input on strip B·34.",
                 "Q3 依 U2 第 3 腳開關有源蜂鳴器；D4 吸收突波。輸入在 B 板第 34 欄。"), ["BUZZER_DRIVE"], [])
    P("Q3", "npn", [("1", "E", "B|B36"), ("2", "B", "B|B37"), ("3", "C", "B|B38")])
    Wr("B|B36", "B|BN:36", "black")
    P("R11", "res", [("1", "", "B|B34"), ("2", "", "B|B37")])
    P("R12", "res", [("1", "", "B|B37"), ("2", "", "B|BN:37")])
    P("D4", "diode", [("1", "K", "B|BP:38"), ("2", "A", "B|B38")], dtype="schottky")
    P("BZ1", "buzzer", [("1", "+", "B|BP:39"), ("2", "−", "B|B38")], off=[39, 47])
    LINK("B|B28", "B|B34", "Z7", "Z8", "BUZZER_DRIVE")
    segs2 = [(0, 1), (1, 0)]; t = first; lv = 1
    while t < 10:
        segs2.append((round(t, 2), lv)); t += 1.15 if lv == 1 else 1.5; lv ^= 1
    SCOPE(T("Z8 check · Buzzer driver + final test", "Z8 檢查 · 蜂鳴器驅動與總測試"),
          T("CH0 on U2 pin 3, CH1 on Q3 collector (buzzer −), 200 ms/div, trigger CH0 rising. Then run the full test list.",
            "CH0 量 U2 第 3 腳、CH1 量 Q3 集極（蜂鳴器負端），200 ms/div，CH0 上升緣觸發。然後做完整測試。"),
          [(T("Open door", "開門"), T("red LED + beeping ≈ 1.9 Hz", "紅燈亮並約 1.9 Hz 嗶嗶響"), None),
           (T("Hold RESET, open, release, close within 3 s", "按住 RESET、開門、放開、3 秒內關門"), T("silent", "安靜"), None),
           (T("Hold RESET, open, release, leave open", "按住 RESET、開門、放開、門不關"), T("alarm after ≈ 3.1 s", "約 3.1 秒後警報"), None),
           (T("Supply current", "供電電流"), T("≈ 14–24 mA idle, ≤ ≈ 55 mA beeping", "待機約 14–24 mA，鳴響時最高約 55 mA"), None)],
          [{"ch0": "U2 pin 3", "ch1": "Q3 collector", "vdiv": 5, "tdiv": "200 ms/div", "trig": "CH0 ↑",
            "traces": [{"ch": 0, "pts": square(7.7, [(0, 0)] + [(a, 1 - b) for a, b in segs2[1:]])}, {"ch": 1, "pts": square(8.7, segs2)}],
            "note": T("CH1 is the mirror image of CH0: about 0.1 V while U2 pin 3 is high (buzzer on), back near 9 V when low.", "CH1 與 CH0 相反：U2 第 3 腳為高時約 0.1 V（蜂鳴器響），為低時回到約 9 V。")}],
          [T("CH1 never low: Q3 E/C swapped or R11 not on the base.", "CH1 不會變低：Q3 E／C 接反或 R11 沒接到基極。"),
           T("Collector low but silent: buzzer + / − reversed.", "集極為低卻不響：蜂鳴器正負接反。")])
