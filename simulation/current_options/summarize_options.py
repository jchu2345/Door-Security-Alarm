#!/usr/bin/env python3
"""Validate completed supplemental runs and write the Chinese result report."""
from pathlib import Path
import importlib.util,json,hashlib,zipfile,gzip
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('options_runner',HERE/'run_options.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
threshold_checks=json.loads((HERE/'threshold_checks/summary.json').read_text())
assert (HERE/'threshold_checks/model_sha256.txt').read_text()==hashlib.sha256((HERE/'models/TC4093_functional.lib').read_bytes()).hexdigest()
assert len(threshold_checks)==6 and all(c['passed'] for c in threshold_checks)
rows=[]
for c in m.CASES:
 n=c['name'];r=json.loads((m.RES/(n+'_summary.json')).read_text())
 assert r['case']==json.loads(json.dumps(c)),n
 assert r['electrical_design_sha256']==m.electrical_digest,n
 assert r['simulation_models_sha256']==m.model_digest,n
 assert (m.RES/(n+'.cir')).read_text()==m.deck(c),n
 log=(m.RES/(n+'.log')).read_text()
 assert 'No. of Data Rows' in log and 'aborted' not in log.lower(),n
 assert r['passed'] and all(x['passed'] for x in r['checks']),n
 rows.append(r)
checks=[x for r in rows for x in r['checks']]
assert len(rows)==13 and len(checks)==212
mdata={'scenarios':len(rows),'assertions':len(checks),'passed':True,'threshold_sanity_assertions':6,'electrical_sha256':m.electrical_digest,'models_sha256':m.model_digest,'options':{'reed':'Y213 normally open (functional contact)','logic':'TC4093BP comparator / event-driven memory functional model, NOT Toshiba vendor model','buzzer':'OBO-35C1 assumed 300 ohm equivalent, NOT actual buzzer model'},'cases':[{k:r[k] for k in ['name','passed','samples']} for r in rows]}
(HERE/'completed_tests.json').write_text(json.dumps(mdata,indent=2))
nom=next(r for r in rows if r['name']=='required_sequence')
nchecks=nom['checks'];delay=next(c['release_to_alarm_s'] for c in nchecks if 'release_to_alarm_s' in c)
latencies=[c['response_ms'] for c in checks if c.get('response_ms') is not None]
delays=[c['release_to_alarm_s'] for c in checks if c.get('release_to_alarm_s') is not None]
vce=max(c['maximum_settled_collector_V'] for c in checks if 'maximum_settled_collector_V' in c)
freq=next(c['frequency_Hz'] for c in nchecks if 'frequency_Hz' in c)
text=f'''# 目前替代零件模擬結果 — 2026-10-16

**13 種情境、212 項檢查全部通過。這是明確假設下的行為與電氣驅動模擬，尚未實測零件。**

本次沿用最終版 1.4 的接線與元件數值，以 Y213 常開磁簧開關、TC4093BP、OBO-35C1 作為選料方向。原版 KiCad 圖和原版驗證紀錄未變更。

| 項目 | 本次結果 |
|---|---|
| 放開 RESET、門仍開著後觸發（標稱） | {delay:.4f} 秒 |
| 放開 RESET 後觸發（已量測案例） | {min(delays):.4f}–{max(delays):.4f} 秒 |
| 一般開門觸發延遲（緩衝時間以外） | {min(latencies):.3f}–{max(latencies):.3f} 毫秒 |
| 蜂鳴器電源間歇頻率（標稱） | {freq:.4f} Hz |
| 驅動電晶體最大穩定導通壓降（全部案例） | {vce:.4f} V，低於 0.3 V 檢查上限 |

通過項目包括長按 RESET 靜音及旁路、放開後超過 3 秒才重新觸發、緩衝內關門不觸發、再次按鍵重新計時、門與按鍵彈跳、同時操作、兩種初始警報狀態、選定的低/高供電及 RC/弱驅動條件，以及 30 次隨機操作。詳細清單見 `completed_tests.json` 和各情境 summary。

## 必須保留的模型限制

- **TC4093BP**：以 [Toshiba 資料表](https://toshiba.semicon-storage.com/info/TC4093BP_datasheet_en_20140301.pdf?did=19435&prodName=TC4093BP) 典型門檻建立專案功能模型。每個輸入由門檻比較器與事件式記憶表示；採假設的 50 ns 狀態延遲、20 ns 輸出轉換、10 ns RC 延遲及有限輸出電阻，含 300 Ω 標稱與 5 kΩ 弱輸出壓力條件。這不是 Toshiba 官方 SPICE 模型，未驗證全部製造、溫度角落或精確功耗。
- **Y213**：常開接點模型，含彈跳測試；未模擬磁鐵距離與機械耐用度。
- **OBO-35C1**：以 **300 Ω 等效負載（9 V 時 30 mA）** 測試驅動。標稱 9 V 供電時，保護後電源約 8.5–8.7 V，實際模擬電流隨端電壓改變。商品工作電流與最低發聲電壓仍待確認；未模擬音量、音頻、啟動突波或內部振盪器。因此通過只適用於此負載假設，不能視為已驗證實際商品。
- 初始狀態案例從已穩定的電源與指定的節點／記憶狀態開始；未驗證電源上升、電池欠壓或實體晶片的開機狀態。
- 3 秒延遲的 RC 容差案例各自調整微調電阻，代表實作時需校準至約 3.1 秒，並非固定旋鈕位置能保證所有零件容差。
- 先前以 TI 框架替換門檻的探索性模擬，在長時間測試遇到收斂失敗或逾時，未收錄於此公開版本，也不列入本次通過結果。中間的原生開關模型也曾收斂中止；最終模型改用比較器與事件式記憶，整套重新模擬，沒有沿用先前的模型通過紀錄，也沒有放寬功能斷言。

另以輸入斜坡檢查 8.5、9、9.5 V 下的六個切換點，全部通過 ±0.05 V 的模型一致性檢查。這是模型實作檢查，不是實體 IC 的量測。

## 重現與追溯

在專案根目錄執行 `python3 simulation/current_options/run_options.py --ngspice /path/to/ngspice`。使用 ngspice 47 / NumPy；各案例保留完整 deck、log、summary 與波形。此報告檢查 13 個 summary 的設定、模型雜湊、電路雜湊和實際 deck 一致，並拒絕中止的執行。

原 KiCad 電氣雜湊：`{m.electrical_digest}`

本次替代模型雜湊：`{m.model_digest}`
'''
(HERE/'Simulation_Result_zh_TW.md').write_text(text)
print(json.dumps(mdata,indent=2))
