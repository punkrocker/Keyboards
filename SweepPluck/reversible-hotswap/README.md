# SweepPluck RH1 凯华 MX 热插拔可翻面版

左右各用一片同样的 PCB。RH1 沿用原版的 95.25 × 80 mm 板框、安装孔和每半边 17 键的 GPIO 映射。PCB 为 1.6 mm 双层板，适用凯华 CPG151101S11 轴座及 MX 兼容的 3 脚或 5 脚轴体。

- [KiCad 工程](SweepPluck-MX-Reversible.kicad_pro) · [PCB](SweepPluck-MX-Reversible.kicad_pcb) · [原理图](SweepPluck-MX-Reversible.kicad_sch)
- [Gerber 和钻孔](SweepPluck-MX-Reversible-gerbers.zip) · [F 面预览](SweepPluck-MX-Reversible-front.svg) · [B 面预览](SweepPluck-MX-Reversible-back.svg)
- [PCB 设计规则及原理图一致性报告](verification/drc-SweepPluck-MX-Reversible.json) · [原理图电气规则报告](verification/erc-SweepPluck-MX-Reversible.json)

## 装配

| 半边 | 轴体从此面装入 | 轴座焊在此面 | 主控 |
| --- | --- | --- | --- |
| 左手 | F 面（LEFT） | B 面 | F 面 L 排 |
| 右手 | B 面（RIGHT） | F 面 | B 面 R 排 |

每个键位只焊一只轴座。每半边装一块 Pro Micro 兼容主控，元件面朝向键盘 PCB。复位、电源开关和 TRRS 插座按选用的键面安装。TRRS 使用直通四极线，R1 接串行 RX，R2 接 VCC，T/S 接 GND。断电并拔掉 USB 后再插拔 TRRS。

键位旁的丝印短线标出该面轴体的金属脚一侧。右手轴体和轴座相对左手旋转 180°，以避开另一套插脚孔和焊盘。

KiCad DRC 和 ERC 均为零违规，PCB 零未连接，与原理图一致。实物装配待验证。首件需检查轴座贴合、轴脚插入和底壳内的轴座净空。

## 重新生成

使用 KiCad 10 的 Python（含 `pcbnew`），并将 `kicad-cli` 和 Java 21 加入 PATH。在 `SweepPluck` 目录运行以下命令。

```sh
python tools/reversible_hotswap.py build
python tools/reversible_hotswap.py complete --jar /path/to/freerouting-2.1.0.jar
python tools/reversible_hotswap.py export
```
