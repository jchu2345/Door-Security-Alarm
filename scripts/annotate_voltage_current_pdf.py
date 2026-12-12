#!/usr/bin/env python3
"""Make an annotated copy of the final KiCad schematic PDF, leaving source intact."""
from pathlib import Path
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'Door_Security_Alarm.pdf'
OUTPUT = ROOT / 'Door_Security_Alarm_Voltage_Current.pdf'
pdfmetrics.registerFont(TTFont('STHeitiTC', '/System/Library/Fonts/STHeiti Medium.ttc', subfontIndex=0))
source = PdfReader(str(SOURCE))
page = source.pages[0]
page_w = float(page.mediabox.width)
page_h = float(page.mediabox.height)
overlay_buffer = BytesIO()
c = canvas.Canvas(overlay_buffer, pagesize=(page_w, page_h), pageCompression=1)

ink = HexColor('#183047')
muted = HexColor('#536779')
state_colors = {
    'N': HexColor('#147D54'),
    'A': HexColor('#B42335'),
    'H': HexColor('#2457A6'),
    'G': HexColor('#087E8B'),
}
state_fills = {
    'N': HexColor('#EEF8F2'),
    'A': HexColor('#FFF1F1'),
    'H': HexColor('#EFF4FF'),
    'G': HexColor('#EDFAFB'),
}

def ypt(top_mm):
    return page_h - top_mm * mm

def draw_top_text(text, x_mm, baseline_top_mm, size, color=ink, font='STHeitiTC'):
    c.setFont(font, size)
    c.setFillColor(color)
    c.drawString(x_mm * mm, ypt(baseline_top_mm), text)

# Compact sheet header in the existing blank margin above the border.
draw_top_text('門警報電路 | 預期電壓 V 與電流 A', 17, 5.5, 8.5, ink)
draw_top_text('估算：9.0 V 輸入、OBO-35C1 蜂鳴器以 8 mA 建模；實物以量測為準。電壓對 GND；量總電流請串聯電表。', 180, 5.4, 6.1, muted)

# Place the state cards in the existing notes/footer area below the y=360 mm
# ground rail. This keeps every schematic wire visible; only old note text is covered.
top = 362.0
height = 45.5
x_positions = [14.0, 126.0, 238.0, 350.0]
card_w = 108.0
cards = [
    ('N', '正常待機 / 門關', [
        'VIN=9.0 V；D1 後 Vs 約 8.5-8.8 V',
        'SENSE=0.09 V；I(R1/R2) 約 0.000087 A',
        'U1 pin1=0 V；pin2 約 Vs；綠 LED=0.00184 A',
        '電池總電流粗估 0.015-0.020 A',
    ]),
    ('A', '警報 / 門開且緩衝已結束', [
        'SENSE 約 8.68 V；U1 pin1 約 8.65 V',
        'C4 / U2 pin2,6：2.93-5.86 V；U2 pin3：0-7.11 V',
        '蜂鳴器 ON 約 0.0078 A；Q3 base 約 0.0063 A',
        '紅 LED 0.00202 A；總流平均約 0.020-0.030 A',
        '蜂鳴器 ON 時整機粗估 0.025-0.035 A；約 1.90 Hz',
    ]),
    ('H', '按住 RESET / 開門旁路', [
        'U2 pin4 約 0.063 V，振盪器保持關閉',
        'C10 約 0.47 V；按鈕電流約 0.0009 A',
        '綠 LED 約 0.00184 A；蜂鳴器 0 A',
        '按住 RESET 可清除鎖存警報',
    ]),
    ('G', '放開 RESET / 3 秒緩衝', [
        '模擬放開至警報約 3.14 秒',
        'C10 由約 0.49 V 上升至 5.86 V',
        '緩衝期間開門仍靜音；逾時後才響',
        '數值是模型預期值，實際延遲需校準 RV1',
    ]),
]
for (state, title, lines), x in zip(cards, x_positions):
    color = state_colors[state]
    y_bottom = ypt(top + height)
    c.setFillColor(state_fills[state])
    c.setStrokeColor(color)
    c.setLineWidth(0.75)
    c.roundRect(x * mm, y_bottom, card_w * mm, height * mm, 2.8 * mm, stroke=1, fill=1)
    draw_top_text(f'{state}  {title}', x + 2.5, top + 5.5, 7.0, color)
    c.setStrokeColor(color)
    c.setLineWidth(0.35)
    c.line((x + 2.5) * mm, ypt(top + 7.3), (x + card_w - 2.5) * mm, ypt(top + 7.3))
    fs = 5.5 if state == 'A' else 6.0
    line_step = 4.7
    for idx, text in enumerate(lines):
        draw_top_text(text, x + 2.5, top + 12.0 + idx * line_step, fs, ink)

c.save()
overlay_buffer.seek(0)
overlay = PdfReader(overlay_buffer).pages[0]
page.merge_page(overlay)
writer = PdfWriter()
writer.add_page(page)
writer.add_metadata({
    '/Title': 'Door Security Alarm - Expected Voltage and Current',
    '/Subject': 'Annotated duplicate of the final schematic with nominal voltage/current by operating state',
    '/Author': 'Door Alarm project',
})
with OUTPUT.open('wb') as f:
    writer.write(f)
print(f'Wrote {OUTPUT}')
print(f'Page size {page_w:.2f} x {page_h:.2f} pt; four state cards added.')
