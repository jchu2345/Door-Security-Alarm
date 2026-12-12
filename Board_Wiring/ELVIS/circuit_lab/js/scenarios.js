/* Guided tour (block by block) and scripted scenarios. Each step may operate the circuit (act),
 * set the time speed, fly the view to a block or parts, and highlight parts / nets. */
window.LAB = window.LAB || {};
LAB.scripts = (function () {
  const Z = (zh, en) => ({ zh, en });
  const alarmed = (s) => { s.reset("armed"); s.setDoor(true); s.settle(0.4); };
  const held = (s) => { alarmed(s); s.setButton(true); s.settle(0.3); };
  const SET_PATH = ["U3A", "R3", "C2", "D2", "R4", "U3B"], RST_PATH = ["U3C", "R6", "C3", "D3", "R7", "U3D"];
  const tour = {
    id: "tour", title: Z("電路導覽", "Circuit tour"),
    steps: [
      { block: null, act: (s) => s.reset("armed"), speed: 1, say: Z(
        "<p>這個門警報由 <b>4 顆 IC</b> 組成，沒有程式：門磁感測 → 邏輯判斷 → 警報記憶 → 燈號與蜂鳴器，另加一個 <b>3 秒緩衝計時器</b>。</p><p>導覽會一區一區拉近講解；任何時候都可以點零件或導線看細節。</p>",
        "<p>The alarm is <b>four ICs</b> and no firmware: door sensor → logic → alarm memory → lamps and buzzer, plus a <b>3-second grace timer</b>.</p><p>The tour zooms into one block at a time; click any part or wire for details.</p>") },
      ...["power", "sensor", "grace", "logic", "latch", "leds", "beep", "buzzer"].flatMap((b) => {
        const n = (LAB.content && LAB.content.blocks[b] && LAB.content.blocks[b].zh.tour.length) || 1;
        const groups = (LAB.why && LAB.why.groups[b]) || [];
        // first how the block works (one sentence per step), then why each of its parts is needed
        return [...Array.from({ length: n }, (_, j) => ({
          block: b, tourBlock: true, sub: j, subN: n + groups.length, speed: 1,
          act: j ? null : b === "latch" ? (s) => { s.setDoor(true); } : b === "power" ? (s) => s.reset("armed") : null,
        })), ...groups.map((g, k) => ({ block: b, tourBlock: true, why: g, sub: n + k, subN: n + groups.length, speed: 1 }))];
      }),
      { block: null, speed: 1, act: (s) => { s.setDoor(false); }, say: Z(
        "<p>導覽結束。紅燈仍亮著——因為正反器記住了警報。<b>按住 RESET</b> 才能解除。</p><p>接著可以從「情境示範」看慢動作的完整過程。</p>",
        "<p>End of the tour. The red lamp is still on because the latch remembers the alarm. <b>Hold RESET</b> to clear it.</p><p>Try the Scenarios for the full sequence in slow motion.</p>") },
    ],
  };

  const scenarios = [
    { id: "open", title: Z("開門 → 立即警報（慢動作）", "Open the door → instant alarm (slow motion)"), desc: Z("從磁簧斷開一路追到蜂鳴器響", "Follow the signal from the reed to the buzzer"),
      steps: [
        { act: (s) => s.reset("armed"), speed: 1, block: null, hl: ["SW2", "R1", "R2", "C1", "D6", "Q2"], say: Z(
          "系統待命：門關著，磁鐵讓<b>磁簧開關 SW2</b> 接通，SENSE 被 R2 拉到約 0.09 V。綠燈亮。按「下一步」開門。",
          "Armed: the door is closed, the magnet holds <b>reed switch SW2</b> closed and SENSE sits at about 0.09 V. Green is on. Press Next to open the door.") },
        { act: (s) => s.setDoor(true), speed: 0.01, until: "SAFE_OR_HELD_down", block: "sensor", hl: ["SW2", "R1", "C1", "U3A"], nets: ["SENSE"], say: Z(
          "開門！磁鐵離開，磁簧斷開。<b>R1 經 C1</b> 把 SENSE 慢慢拉高（τ = 100 kΩ × 100 nF = 10 ms），超過施密特門檻 U3A 才認定「門開」。（速度 1/100）",
          "Door opens! The magnet leaves and the reed opens. <b>R1 charges C1</b>, so SENSE rises slowly (τ = 100 kΩ × 100 nF = 10 ms); U3A sees “open” only above its Schmitt threshold. (Speed 1/100)") },
        { speed: 0.01, until: "SET_ALARM_up", focus: SET_PATH, hl: SET_PATH, nets: ["SAFE_OR_HELD", "SET_RC", "SET_ALARM"], say: Z(
          "U3A 輸出 SAFE_OR_HELD 變低。C2 經 <b>R3 慢慢放電</b>（又是 10 ms），SET_RC 掉到門檻以下時 U3B 輸出 <b>SET_ALARM</b> 變高。這段延遲濾掉雜訊，也是互鎖的一部分。",
          "U3A pulls SAFE_OR_HELD low. C2 <b>discharges slowly through R3</b> (another 10 ms); when SET_RC falls below the threshold U3B raises <b>SET_ALARM</b>. The delay rejects noise and is half of the interlock.") },
        { speed: 0.05, block: "latch", hl: ["U1A", "U3B"], nets: ["SET_ALARM", "ALARM_ACTIVE", "NORMAL"], say: Z(
          "SET_ALARM 把 <b>U1A 正反器</b>設定：Q（ALARM_ACTIVE）= 高、Q̅（NORMAL）= 低。從開門到這裡約 18 ms。之後就算門關上，正反器也會<b>記住</b>。",
          "SET_ALARM <b>sets the U1A latch</b>: Q (ALARM_ACTIVE) high, Q̅ (NORMAL) low, about 18 ms after the door opened. From now on it <b>remembers</b>, even if the door closes.") },
        { speed: 0.2, block: "leds", say: Z(
          "ALARM_ACTIVE 經 R8 讓 <b>Q1 飽和導通</b>，紅燈 D5 亮（約 2 mA，由 R13 限流）；NORMAL 變低，Q2 截止，綠燈滅。LED 電流不經過 CMOS 晶片。",
          "ALARM_ACTIVE drives <b>Q1 into saturation</b> through R8; red D5 lights (about 2 mA, set by R13). NORMAL goes low, Q2 turns off, green goes dark. The LED current never flows through the CMOS chip.") },
        { speed: 1, block: "beep", say: Z(
          "NORMAL 也接到 Q4：<b>Q4 截止</b>後 R17 把 TIMER_ENABLE 拉高，U2 的 RESET 被放開，開始振盪——C4 在 ⅓ 與 ⅔ VDD 之間反覆充放電，約 <b>1.9 Hz</b>。",
          "NORMAL also feeds Q4: once <b>Q4 turns off</b>, R17 pulls TIMER_ENABLE high, U2 is released from reset and oscillates. C4 charges and discharges between ⅓ and ⅔ VDD, about <b>1.9 Hz</b>.") },
        { speed: 1, block: "buzzer", say: Z(
          "U2 輸出高時經 R11 讓 <b>Q3 飽和</b>，有源蜂鳴器自己產生音調；輸出低時停。這就是「嗶—嗶—」的節奏。（右上角 🔈 可開聲音）",
          "When U2's output is high, R11 <b>saturates Q3</b> and the active buzzer makes its own tone; when low it stops. That is the beep-beep rhythm. (Turn on sound with 🔈.)") },
      ] },
    { id: "memory", title: Z("關門後警報仍持續（記憶）", "Close the door: the alarm stays (memory)"), desc: Z("正反器只認 SET、RESET", "The latch only listens to SET and RESET"),
      steps: [
        { act: alarmed, speed: 1, block: null, say: Z("目前在警報中：紅燈亮、蜂鳴器響。下一步把門關上。", "The alarm is on: red lamp and buzzer. Next, close the door.") },
        { act: (s) => s.setDoor(false), speed: 1, block: "latch", hl: ["U1A", "U3B", "SW2"], nets: ["SET_ALARM", "ALARM_ACTIVE"], say: Z(
          "關門：SENSE 回到低，SET_ALARM 放開。但 U1A <b>沒有收到 RESET</b>，Q 保持高——紅燈和蜂鳴器繼續。要解除必須按 RESET。",
          "Door closed: SENSE goes low and SET_ALARM releases. But U1A <b>never received RESET</b>, so Q stays high and the lamp and buzzer continue. Only RESET clears it.") },
      ] },
    { id: "reset", title: Z("按住 RESET：清除＋旁路（互鎖慢動作）", "Hold RESET: clear + bypass (interlock in slow motion)"), desc: Z("看 SET 先放開、RESET 才建立", "Watch SET release before RESET asserts"),
      steps: [
        { act: alarmed, speed: 1, block: null, say: Z("警報中，門開著。下一步會<b>按住 RESET</b>（速度降到 1/100）。", "Alarm on, door open. Next we <b>hold RESET</b> (speed 1/100).") },
        { act: (s) => s.setButton(true), speed: 0.01, until: "SET_ALARM_down", block: "grace", hl: ["SW1", "R5", "U4", "D7", "R19", "C10"], nets: ["BUTTON_N", "GRACE_HIGH", "GRACE_RC"], say: Z(
          "按下：BUTTON_N 被拉到 0 V，低於 ⅓ VDD，<b>U4 立刻觸發</b>，GRACE_HIGH 變高。U4 的 DISCH 同時放開 C10；C10 被 R18 + RV1 稍微充起來，但會被 D7、R19 鉗在約 0.6 V，按多久都不會再往上充。",
          "Pressed: BUTTON_N drops to 0 V, below ⅓ VDD, so <b>U4 triggers at once</b> and GRACE_HIGH goes high. U4's DISCH lets go of C10; R18 + RV1 lift it a little, but D7 and R19 clamp it near 0.6 V however long you hold.") },
        { speed: 0.01, until: "RESET_ACTIVE_up", focus: [...SET_PATH, ...RST_PATH], hl: [...SET_PATH, ...RST_PATH], nets: ["RESET_N", "SET_RC", "RESET_RC", "SET_ALARM", "RESET_ACTIVE"], say: Z(
          "U3C 把 RESET_N 拉低，兩件事同時開始：U3A 輸出變高，經 <b>D2 快速</b>（約 0.1 ms）把 SET_RC 充回去 → SET_ALARM 先放開；RESET 那邊要經 <b>R6 慢慢</b>讓 C3 放電（10 ms）。看示波器：SET 先落下，約 9 ms 後 RESET 才升起——這段<b>死區時間</b>保證兩個命令不會同時為高。",
          "U3C pulls RESET_N low and two things start: U3A goes high and <b>D2 quickly</b> (≈0.1 ms) recharges SET_RC, so SET_ALARM releases first; on the RESET side C3 must discharge <b>slowly through R6</b> (10 ms). On the scope SET falls about 9 ms before RESET rises: this <b>dead time</b> keeps both commands from being high together.") },
        { speed: 0.1, block: "latch", hl: ["U1A", "Q1", "Q2", "Q4", "D5", "D6"], nets: ["RESET_ACTIVE", "ALARM_ACTIVE", "NORMAL"], say: Z(
          "RESET_ACTIVE 讓 U1A 重置：Q = 低、Q̅ = 高。紅燈滅、綠燈亮，Q4 導通把 U2 關掉，蜂鳴器停。只要<b>一直按住</b>，開著門也不會再觸發。",
          "RESET_ACTIVE resets U1A: Q low, Q̅ high. Red off, green on, Q4 conducts and stops U2, the buzzer goes quiet. As long as you <b>keep holding</b>, an open door cannot trigger it.") },
      ] },
    { id: "grace", title: Z("放開 RESET → 3 秒緩衝（門開著）", "Release RESET → 3-second grace (door open)"), desc: Z("看 C10 充到 ⅔ VDD", "Watch C10 charge to ⅔ VDD"),
      steps: [
        { act: held, speed: 1, block: "grace", say: Z("現在按住 RESET、門開著，所以安靜。下一步<b>放開按鈕</b>。", "RESET is held and the door is open, so it is quiet. Next, <b>release the button</b>.") },
        { act: (s) => s.setButton(false), speed: 1, block: "grace", hl: ["U4", "R18", "RV1", "C10"], nets: ["GRACE_RC", "GRACE_FEED", "GRACE_HIGH"], say: Z(
          "放開：TRIG 回到高，但 U4 輸出<b>維持高</b>。C10 經 R18 + RV1（約 300 kΩ）開始充電——看 C10 的電量條和示波器上的爬升，右側顯示剩餘時間。",
          "Released: TRIG goes high but U4's output <b>stays high</b>. C10 now charges through R18 + RV1 (about 300 kΩ): watch its level bar and the scope; the panel shows the time left.") },
        { speed: 1, block: "grace", nets: ["GRACE_RC", "GRACE_HIGH", "RESET_ACTIVE", "SET_ALARM"], say: Z(
          "C10 到 <b>⅔ VDD（約 5.8 V）</b>時，U4 的比較器把輸出拉低，DISCH 把 C10 放掉。GRACE_HIGH 變低 → RESET 解除 → 門還開著，所以約 <b>3.1 秒</b>時警報觸發。",
          "When C10 reaches <b>⅔ VDD (about 5.8 V)</b>, U4's comparator pulls the output low and DISCH empties C10. GRACE_HIGH falls, RESET releases, the door is still open, so the alarm fires at about <b>3.1 s</b>.") },
      ] },
    { id: "close", title: Z("緩衝內關門 → 不警報", "Close within the grace → no alarm"), desc: Z("合法進出的用法", "How you walk out without an alarm"),
      steps: [
        { act: held, speed: 1, block: "grace", say: Z(
          "按住 RESET、門開著：安靜。下一步會<b>放開 RESET，並在 0.5 秒後把門關上</b>——就像人走出門外再把門帶上。",
          "RESET is held and the door is open: quiet. Next we <b>release RESET and close the door 0.5 s later</b>, as if you stepped out and pulled the door shut.") },
        { act: (s) => { s.setButton(false); s.settle(0.5); s.setDoor(false); }, speed: 1, block: "grace", hl: ["U4", "C10", "SW2", "U3A"], nets: ["GRACE_RC", "GRACE_HIGH", "SENSE"], say: Z(
          "已放開 RESET，門也在緩衝內關上了：SENSE 回到低。右側「緩衝剩餘」正在倒數；緩衝結束時 U3A 看到的是「門關」，<b>SET 不會出現</b>——安靜。",
          "RESET released and the door closed within the grace: SENSE is low again. “Grace left” on the right is counting down; when it runs out U3A sees a closed door, so <b>SET never appears</b>: quiet.") },
        { act: (s) => { for (let k = 0; k < 40 && s.u4; k++) s.settle(0.1); s.settle(0.2); }, speed: 1, block: null, say: Z(
          "緩衝已結束，回到一般監控（綠燈亮、安靜）。下一步再開門，看它是否<b>立即</b>警報。",
          "The grace is over and the alarm is armed again (green, quiet). Next, open the door and see whether it alarms <b>at once</b>.") },
        { act: (s) => s.setDoor(true), speed: 1, block: null, say: Z("立即警報（約 18 ms）。", "Instant alarm (about 18 ms).") },
      ] },
    { id: "power", title: Z("重新上電：要手動初始化", "Power cycle: initialise by hand"), desc: Z("CD4013 上電狀態不確定", "The CD4013 powers up in a random state"),
      steps: [
        { act: (s) => s.setPower(false), speed: 1, block: "power", say: Z("拔掉電池：C6 讓電壓慢慢下降，所有邏輯失去記憶。", "Battery removed: C6 lets the rail sag slowly and every gate loses its state.") },
        { act: (s) => s.setPower(true), speed: 1, block: null, say: Z(
          "重新上電：CD4013 的 Q 是<b>隨機</b>的，可能一上電就警報。所以使用前要：關門 → 按一下 RESET → 等 3 秒緩衝結束。",
          "Power back: the CD4013's Q is <b>random</b>, so it may alarm straight away. Before use: close the door, press RESET once, wait for the 3-second grace.") },
      ] },
  ];
  return { tour, scenarios };
})();
