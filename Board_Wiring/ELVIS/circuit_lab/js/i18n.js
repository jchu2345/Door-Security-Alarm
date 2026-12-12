/* UI strings (the circuit explanations live in content.js). */
window.LAB = window.LAB || {};
LAB.I18N = {
  zh: {
    eyebrow: "門磁警報器 rev 1.4 · 洞洞板 52 × 34", h1: "電路原理動畫",
    vSch: "電路圖", vPb: "洞洞板", vBoth: "並排",
    tour: "導覽", scen: "情境示範", pause: "暫停", play: "播放", sound: "聲音",
    speedTitle: "時間速度", sp1: "1×", sp10: "1/10", sp100: "1/100", sp1000: "1/1000",
    red: "紅燈 警報", green: "綠燈 正常", buzz: "蜂鳴器",
    doorOpen: "🚪 門開著（點我關門）", doorClosed: "🚪 門關著（點我開門）",
    resetSub: "按住", resetHeld: "按住中", power: "電源", powerOn: "電源 開", powerOff: "電源 關",
    vdd: "+9V 電源軌", itot: "總電流", grace: "緩衝剩餘", tsim: "模擬時間", graceNone: "—", state: "狀態",
    stArmed: "監控中", stAlarm: "警報！", stHeld: "旁路（按住）", stGrace: "緩衝中", stOff: "斷電", stBoth: "S、R 同時高",
    legV: "線色＝電壓 0 V → 9 V", legI: "流動的點＝電流方向（越快越大）", legClick: "點任何零件或導線看原理",
    legPb: "元件面 · 錫橋（銅色）在焊接面", legPbV: "跳線和錫橋依電壓上色",
    next: "下一步 ▶", prev: "◀ 上一步", done: "完成", hint: "空白鍵／→ 下一步 · ← 上一步 · F 全螢幕 · Esc 結束",
    tourK: "導覽", scenK: "情境",
    full: "全螢幕", exitFull: "離開全螢幕", fit: "顯示全圖", doorOpenS: "🚪 門開", doorClosedS: "🚪 門關", autoPaused: "⏸ 已停在這一刻——看示波器，按「下一步」繼續", role: "作用", why: "為什麼需要它", whyK: "為什麼需要這些元件？", how: "原理", note: "注意", live: "現在的狀態", pins: "接腳", conn: "這條線連到", meaning: "高／低代表",
    hi: "高", lo: "低", flo: "浮動", toScope: "加入示波器", inScope: "已在示波器 ✓", showBoard: "在洞洞板上找", showSch: "在電路圖上找",
    block: "區塊", net: "導線", part: "零件", jumper: "跳線", bridge: "錫橋", holes: "孔位",
    on: "導通", off: "截止", lit: "亮", dark: "滅", closed: "接通", open: "斷開", charging: "充電中", discharging: "放電中", steady: "穩定",
    fwd: "順向導通", rev: "不導通（逆偏或電壓不足）", sat: "飽和導通", cut: "截止",
    current: "電流", voltage: "電壓", across: "兩端電壓", power_: "功率", level: "充電程度",
    introK: "開始", introH: "這是什麼",
    intro: `<p>這頁會即時模擬整個門警報電路，用動畫畫出每一條線的<b>電壓</b>（顏色）和<b>電流</b>（流動的點）。</p>
<ol><li>按右邊的 <b>門</b> 開關門，按住 <b>RESET</b> 解除警報（鍵盤：<kbd>D</kbd> 開關門、按住 <kbd>R</kbd>）。</li>
<li><b>點任何零件或導線</b>，這裡會說明它的作用、原理和現在的數值。</li>
<li>上方 <b>導覽</b> 一區一區講解；<b>情境示範</b> 自動操作並慢動作播放。</li>
<li>速度調到 <b>1/100</b> 或 <b>1/1000</b>，可以看到毫秒級的互鎖時序。</li></ol>
<p>下方示波器顯示關鍵訊號；在導線說明裡按「加入示波器」可以加更多。</p>`,
    scopeT: "示波器", scopeWin: "視窗",
    laneDoor: "門開", laneBtn: "RESET 鍵", laneBuzz: "蜂鳴器",
    boardU: "這顆 IC 裡有：", powerBlock: "電源", noContent: "（說明載入中）",
    floating: "浮動（沒有電流，數值不固定）",
  },
  en: {
    eyebrow: "Door alarm rev 1.4 · perfboard 52 × 34", h1: "How the circuit works",
    vSch: "Schematic", vPb: "Perfboard", vBoth: "Side by side",
    tour: "Tour", scen: "Scenarios", pause: "Pause", play: "Play", sound: "Sound",
    speedTitle: "Time speed", sp1: "1×", sp10: "1/10", sp100: "1/100", sp1000: "1/1000",
    red: "Red alarm", green: "Green normal", buzz: "Buzzer",
    doorOpen: "🚪 Door open (click to close)", doorClosed: "🚪 Door closed (click to open)",
    resetSub: "hold", resetHeld: "held", power: "Power", powerOn: "Power on", powerOff: "Power off",
    vdd: "+9V rail", itot: "Supply current", grace: "Grace left", tsim: "Sim time", graceNone: "—", state: "State",
    stArmed: "Armed", stAlarm: "ALARM!", stHeld: "Bypass (held)", stGrace: "Grace", stOff: "Off", stBoth: "S and R both high",
    legV: "Wire colour = voltage 0 V → 9 V", legI: "Moving dots = current (faster = more)", legClick: "Click any part or wire",
    legPb: "Component side · solder bridges (copper) are underneath", legPbV: "Jumpers and bridges coloured by voltage",
    next: "Next ▶", prev: "◀ Back", done: "Done", hint: "Space / → next · ← back · F fullscreen · Esc ends",
    tourK: "Tour", scenK: "Scenario",
    full: "Fullscreen", exitFull: "Exit fullscreen", fit: "Show everything", doorOpenS: "🚪 Open", doorClosedS: "🚪 Closed", autoPaused: "⏸ Paused at this moment: look at the scope, then press Next", role: "What it does", why: "Why it is needed", whyK: "Why are these parts here?", how: "How it works", note: "Note", live: "Right now", pins: "Pins", conn: "This wire connects", meaning: "High / low means",
    hi: "high", lo: "low", flo: "floating", toScope: "Add to scope", inScope: "On the scope ✓", showBoard: "Find on the perfboard", showSch: "Find on the schematic",
    block: "Block", net: "Wire", part: "Part", jumper: "Jumper", bridge: "Solder bridge", holes: "Holes",
    on: "on", off: "off", lit: "lit", dark: "dark", closed: "closed", open: "open", charging: "charging", discharging: "discharging", steady: "steady",
    fwd: "forward, conducting", rev: "not conducting", sat: "saturated (on)", cut: "cut off",
    current: "Current", voltage: "Voltage", across: "Across it", power_: "Power", level: "Charge",
    introK: "Start", introH: "What this is",
    intro: `<p>This page simulates the whole door-alarm circuit live and animates every wire's <b>voltage</b> (colour) and <b>current</b> (moving dots).</p>
<ol><li>Use <b>Door</b> on the right to open or close the door and hold <b>RESET</b> to clear an alarm (keys: <kbd>D</kbd>, hold <kbd>R</kbd>).</li>
<li><b>Click any part or wire</b> to see what it does, how it works and its live values.</li>
<li><b>Tour</b> walks through the blocks; <b>Scenarios</b> operate the circuit for you in slow motion.</li>
<li>Set the speed to <b>1/100</b> or <b>1/1000</b> to watch the millisecond interlock timing.</li></ol>
<p>The scope below shows the key signals; add more with “Add to scope” on any wire.</p>`,
    scopeT: "Scope", scopeWin: "window",
    laneDoor: "Door open", laneBtn: "RESET key", laneBuzz: "Buzzer",
    boardU: "This IC contains:", powerBlock: "Power", noContent: "(text loading)",
    floating: "floating (no current, value not defined)",
  },
};
