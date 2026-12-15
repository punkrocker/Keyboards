"""Combine verified MCU board views with battery and power pad coordinates."""
from pathlib import Path
import csv
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'power-guide' / 'combined_solder_LEFT_RIGHT.png'
rows = list(csv.DictReader((ROOT / 'SweepPluck-pins.csv').open(encoding='utf-8-sig')))
im = Image.new('RGB', (2600, 2300), '#eef3f8')
d = ImageDraw.Draw(im)
def text(x, y, s, size=30, color='#17354b'):
    d.text((x, y), s, font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', size), fill=color)
text(60, 30, 'SweepPluck · 左右手 MCU / 电源开关 / 电池焊接总图', 54)
text(60, 110, '从键轴安装面观察，主键区朝上。右手已镜像，请勿再次翻转图。', 34)
for back in (False, True):
    side = 'RIGHT' if back else 'LEFT'
    ox = 1330 if back else 50
    text(ox, 185, '右手：B 面 · R 组 · USB 朝右 →' if back else '左手：F 面 · L 组 · ← USB 朝左', 37)
    # Reuse the validated actual-board MCU overlay without its surrounding text.
    board = Image.open(ROOT / 'tools' / 'assets' / f'solder_base_{side}.png').convert('RGB')
    bd = ImageDraw.Draw(board)
    def pos(r):
        x = float(r['x_mm']) - 35.475
        if back:
            x = 95.25 - x
        return x / 95.25 * 1050, (float(r['y_mm']) - 50.475) / 79.9846 * 882
    for ref, label, color in [('BATP1', '+ BAT', '#d42b35'), ('BATG1', '− GND', '#235bcc')]:
        p = next(r for r in rows if r['reference'] == ref)
        x, y = pos(p)
        bd.ellipse((x-17,y-17,x+17,y+17), outline=color, width=5)
        tx = x+30 if not back else x-145
        bd.text((tx,y-18), label, font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',27), fill=color)
    for r in rows:
        if r['reference'] == 'SW_POWER1' and r['copper_layers'] == ('B.Cu' if back else 'F.Cu'):
            x,y=pos(r)
            bd.ellipse((x-9,y-9,x+9,y+9),outline='#ad5900',width=4)
            bd.text((x-8,y-38),r['pad'],font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',23),fill='#ad5900')
    im.paste(board.resize((1200,1008),Image.Resampling.LANCZOS),(ox,250))
    text(ox, 1275, '下图放大同一焊接区域（绿色圈 = MCU 焊孔）', 30)
    detail=board.crop((0 if not back else 470, 605, 580 if not back else 1050, 880))
    im.paste(detail.resize((1200,649),Image.Resampling.LANCZOS),(ox,1330))
text(60, 2000, '① MCU：每侧只焊绿色两排，共 24 孔；另一组留空。元件面 / USB 面朝 PCB，排针留足高度。', 32)
text(60, 2050, '② 电池：正极 → 红圈 BATP1 / BAT；负极 → 蓝圈 BATG1 / GND。按电池实际极性核对。', 32)
text(60, 2100, '③ 开关：1 脚悬空，2 脚 BAT，3 脚 RAW；三脚及外壳固定焊盘分别焊牢，不能连锡。', 32)
text(60, 2150, '供电：电池 + → BAT → 开关 2–3 → RAW → MCU；电池 − → GND。ON 时 2–3 导通。', 32)
text(60, 2210, '焊前断开 USB 和电池。RAW 输入、电池电压与充电功能按实际主控核对；PCB 无独立充电电路。', 30, '#a32d35')
im.save(OUT)
print(OUT)

