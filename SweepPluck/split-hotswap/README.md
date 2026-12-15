# SweepPluck SH1 左右分体热插拔版

SH1 保留 SweepPluck 原来的 17 键键位、19.05 mm 键距、拇指键位置和每半边 95.25 × 80 mm 板框。左右使用各自的 PCB，右手键位按原设计镜像。开关从正面装入，轴座在背面。两块板均为 1.6 mm、双层，使用 Pro Micro 兼容主控。

| 版本 | 轴座 | 轴体 |
| --- | --- | --- |
| [MX 左板](mx/left/SweepPluck-MX-Left.kicad_pro) · [MX 右板](mx/right/SweepPluck-MX-Right.kicad_pro) | 凯华 CPG151101S11 | MX 兼容 3 脚或 5 脚 |
| [Choc 左板](choc/left/SweepPluck-Choc-Left.kicad_pro) · [Choc 右板](choc/right/SweepPluck-Choc-Right.kicad_pro) | 凯华 CPG135001S30 | Choc V1（PG1350） |

## 制板文件

| 版本 | 左右拼板 | 独立下单 |
| --- | --- | --- |
| MX | [Gerber + 钻孔](mx/SweepPluck-MX-Panel-gerbers.zip) · [正面预览](mx/SweepPluck-MX-Panel-front.svg) | [左板](mx/left/SweepPluck-MX-Left-gerbers.zip) · [右板](mx/right/SweepPluck-MX-Right-gerbers.zip) |
| Choc V1 | [Gerber + 钻孔](choc/SweepPluck-Choc-Panel-gerbers.zip) · [正面预览](choc/SweepPluck-Choc-Panel-front.svg) | [左板](choc/left/SweepPluck-Choc-Left-gerbers.zip) · [右板](choc/right/SweepPluck-Choc-Right-gerbers.zip) |

四块独立板和两套拼板的 KiCad DRC 均为零违规、零未连接。四份原理图的 ERC 与原理图一致性检查均通过。实物装配待验证。

## 分开与连接

- 分开下单可用各半边的 Gerber。合并下单可用同一轴座版本的 Panel Gerber。拼板中间只有两条带邮票孔的机械连接，左右电路相互独立。贴装前沿孔排折断连接条并修整毛刺。
- 装好后，用一根直通的 **3.5 mm 四极 TRRS** 线连接两个内侧插座 J1。关电并拔掉 USB 后再插拔 TRRS。不要用三极 TRS 线。
- TRRS 接线为 R1 → 串行 RX、R2 → VCC、T/S → GND。原板的每键独立 GPIO 映射保持一致。主控装在正面，元件面朝键盘 PCB。

## 首件装配

每半边需要 17 只相应轴座和轴体、1 个 Pro Micro 兼容主控和 1 个 PJ-320A 兼容插座。板上还留有复位开关、电池焊点和电源滑动开关的位置。旧定位板的轴孔位置可用作参考，底壳需要适配移到内侧的 TRRS 插座，并给背面的轴座留空间。首件检查轴座、主控和插座的实物配合。

## 重新生成

需要 KiCad 10 的 Python、可从 PATH 调用的 `kicad-cli`，以及 Java 21 和 Freerouting 2.1.0。将 `MX` 换成 `Choc` 可生成矮轴版本。

```sh
python tools/split_hotswap.py MX Left build
python tools/split_hotswap.py MX Left complete --jar /path/to/freerouting-2.1.0.jar
python tools/split_hotswap.py MX Left export
python tools/split_hotswap.py MX Right build
python tools/split_hotswap.py MX Right complete --jar /path/to/freerouting-2.1.0.jar
python tools/split_hotswap.py MX Right export
python tools/split_hotswap.py MX Panel build
python tools/split_hotswap.py MX Panel export
```

中间可掰断的两条连接与内侧插座参考 [Sweep High](https://github.com/davidphilipbarr/Sweep/tree/main/Sweep%20High)。轴座尺寸参考 [MX 数据手册](https://mkbd.ru/datasheets/Kailh/Kailh_hotswap-socket_MX-CPG151101S11.pdf)、[Choc 数据手册](https://cdn-shop.adafruit.com/product-files/5118/5118-Choc-Socket.pdf)和 [foostan/kbd 封装](https://github.com/foostan/kbd/tree/1f12004a1c9714d0eabec4028c9ae4b259b41562/kicad-footprints/kbd.pretty)。
