# DM32-nxdn-p25 — 适用于宝锋 DM-32UV 的 NXDN-P25-DM32 多模固件

[English](README.md) · **中文**

本仓库 fork 自 [donttellmeimcute/DM32-nxdn-p25](https://github.com/donttellmeimcute/DM32-nxdn-p25)，原作者 **lyra XE1POC**。本仓库保留上游固件，并加入下述修改。

面向 **宝锋 DM-32UV** 的开源固件，支持 **DMR、P25、NXDN48、NXDN96、M17、YSF 和 D-STAR**。
VFO 可接收 88 MHz 以上、108 MHz 以下的**商用 FM**。要收听 **105.7 MHz**，
输入 **1 0 5 7** 并按 **OK**。需关闭 **RX past bands**。108 MHz 起开始 AM 接收。
**66 至 88 MHz**（含）可在 VFO 和已存信道中以 12.5 或 25 kHz 带宽接收模拟 FM。其灵敏度仍需在 DM-32UV 上测试。自 2026 年 11 月 17 日起，基于当前
[RadioFoundry](https://github.com/RadioFoundry/RadioFoundry)（commit `e89121e9`，已含 P25 和 NXDN）加上
本分支在 [`integration/current/base.patch`](integration/current/base.patch) 中的修改构建。源自
[Open25-DM32](https://github.com/tylerwatt12/Open25-DM32)（tylerwatt12）。上游由 **lyra XE1POC** 维护。

> 实验性固件。使用风险自负，仅限你持有执照的频率，并备份你的电台。
>
> **关于 AES-256：** 仅用于获准加密的商业 / Part 90 系统。不要在业余频段使用：业余业务即使有执照也是明话。

## 数字模式

| 模式 | 官方构建中可用 |
|---|---|
| DMR | Tier II 常规和 Tier III 集群，支持 RX 和 TX |
| P25 | Phase 1 常规和集群，支持 RX 和 TX |
| NXDN48 | 4,800 bit/s，6.25 kHz 信道，常规和 Type-C 集群 |
| NXDN96 | 9,600 bit/s，12.5 kHz 信道，常规和 Type-C 集群 |
| M17 | Codec 2 语音，可选择 CAN 和目标。实验性 |
| YSF | System Fusion V/D-1、DN 和 VW |
| D-STAR | VFO 和存储信道中的 DV 单工。保存已在软件中验证；RF 测试待完成 |

## 卫星跟踪

选择 **卫星跟踪** 固件（发布页的 `rfoundry-dm32-satellite-…`，或在自定义构建中勾选“卫星跟踪”）。它在 FM 上增加过境预测和多普勒调谐。该版本通过省去 M17 和 D-STAR 来腾出 RAM。用
[RadioFoundry 客户端](https://github.com/RadioFoundry/RadioFoundry/blob/e51c5e81cdfc8af8c03f47c6c974d6fe14153e40/docs/user/18-satellite.md)
安装 TLE，然后打开 **菜单 → 工具 → 卫星**。计算使用 GPS 位置和 UTC 时间，或固定位置和有效的时间基准。

## 使用 CHIRP 编程

社区提供了一个测试版驱动，适用于 [PocketCHIRP](https://pocketchirp.com)
和 [桌面版 CHIRP](https://chirpmyradio.com)。

- **最新驱动（2026 年 11 月 29 日）：** [`pc_dm32uv_multimode.py`](https://github.com/user-attachments/files/35578823/pc_dm32uv_multimode.py)，由 @mjwgeek 在 [issue #152](https://github.com/donttellmeimcute/DM32-nxdn-p25/issues/152) 发布。PocketCHIRP 更新仍待作者发布。
- **上一版：** [带名称修复的驱动](https://github.com/donttellmeimcute/DM32-nxdn-p25/issues/116#issuecomment-7207860534)，基于固件 `8ec4a85d` 准备。

在桌面版 CHIRP 中，打开“帮助 → 开发者模式”，再用“文件 → 载入模块”加载该 Python 文件，然后选择 **PC-DM-32UV Multimode** 型号。该驱动是外部贡献，尚未在本仓库中用当前固件验证。写入电台前请先备份 codeplug，并先测试读取。

## RSSI 曲线

打开 **菜单 → 工具 → RSSI 曲线** 查看当前调谐频率的 dBm 强度，
即使开启静噪（没有声音），也能显示信号强度。**上/下** 在 2、5、10、20 和 30 秒窗口之间切换。
**OK** 在固定刻度（−150 至 −30 dBm）和自动刻度之间切换。固定刻度在旋转定向天线时保留参考。
空隙表示漏掉了一次接收机读数。

## Monitor Scan 与实验性 Morse

当前发布只保留标准版和卫星版，两者都包含 Frequency Scan、Morse 和 POCSAG 发射，
不再单独发布 experimental 包。原有二进制文件名、`rfoundry-release/1` 清单与
`SHA256SUMS` 格式不变。卫星版仍不包含 M17 和 D-STAR。
进度与验证范围见 [本次集成记录](docs/release-2026-12-22.md)。

Monitor Scan 会扫描 VHF/UHF 网格，用 RSSI 决定
何时尝试解码器，并让电台保持只收。
你可以停在某个结果上收听，并把频率保存为
RX Only 信道。在 VFO 中打开快捷菜单，按 **#** 进入
**信号 → 近距离扫描**。选择 **Digital** 可搜索 DMR、NXDN、YSF
以及本构建中启用的其他数字模式。

Morse 工具可解码 FM 音频或 RF 包络脉冲，并可在扬声器上练习文本、CQ、呼号和 73。
标准配置默认启用 Frequency Scan 与 Morse，可在刷机工具的 **Custom Modes** 中关闭。
包含 P25、NXDN 或 YSF 基带路径时，也默认启用 POCSAG 发射。
新增寻呼发射路径仍待实机验证。
参阅 [配置、验证与 RF 限制](docs/monitor-scan-cw.md)。

## 状态（2026 年 11 月 24 日）

最新可安装版本见 [Releases](../../releases)；刷机工具会同步 CI 发布的镜像。主机测试不能替代声学或 RF 测量。

| 功能 | 状态 |
|---|---|
| 基础版本 | RadioFoundry `e89121e9`，已安装在作者电台上并可启动，加上 `integration/current/base.patch`。包含在 HR_C7000 上测得的 P25/NXDN TX 偏差（RadioFoundry #644） |
| 快捷数字选择器 | 在**快捷菜单**中，**Code** 编辑 NAC/RAN/DG-ID；**TG** 输入 P25/NXDN 组；**Dest** 编辑 YSF 目标。保存信道前均为临时修改 |
| 区域扫描 | **工具 › Zone Scan Speed** 调整空闲信道停留时间，最低 25 ms；数字信号捕获时间和通话挂起时间不会缩短 |
| P25/VW 语音电平 | IMBE 编码器 PCM 输入校准为 ×4（12 dB），带饱和、不溢出；主机增益与限幅测试。空口声学对比待完成 |
| 双守 | 第三行 DMR 采用一种显示方式，在 PTT 指示旁保留完整色码；移植 RadioFoundry #856 及其后续，`uiSim --layout` 无问题 |
| NXDN 双守中的 DMon | 每个信道在切换时保留自己的数字监听；Monitor 的按下/松开作用于当前选中时隙，即使停留切换到另一信道；切换信道/VFO 会清除锁存。主机回归测试：两个 NXDN96、500 次切换、按下/松开之间 B→A 跳转。[#65](../../issues/65) 的噪声仍需在电台上做声学测试 |
| YSF | V/D-1、DN、VW、DG-ID、Group/CQ 目标和呼号元数据。RX 根据收到的 `DT` 选择 AMBE 或 IMBE，即使 TX 配置为其他模式，并在结束时恢复 TX 路径；主机 PCM 帧与 PTT 交叉回归。与 Pi-Star/电台的确认仍待 [#64](../../issues/64) |
| ARC4 DMR | Motorola Enhanced Privacy（ALG `0x21`，5 字节密钥），TX/RX 和迟到入网。主机测试及[用户互操作报告](../../issues/28#issuecomment-7068964195) |
| 空口 NXDN96 | DSD+ 可同步并解码本固件的 NXDN96 通话（11 月 18 日 13:45：TG 91、RID 321、RAN 22，语音帧正常） |
| NXDN48/NXDN96 集群（Type-C） | **新增**（`nxdn-trunking.patch`）。带有 *Trunked* 的 NXDN 信道（或 NXDN VFO）驻留在控制信道（其 RX 频率），解码 CAC，并跟随其组、全呼及其单元 ID（或所有组）的 `VCALL_ASSGN` 授权。**带 TX**：进行注册（`REG_REQ`），按下 PTT 时请求语音信道（`VCALL_REQ`，在信道 TX 频率上发 Long CAC）；分配后在语音信道入口频率的 RTCH 上发射。频率来自 DFA（`SITE_INFO`、OFN/IFN）或线性计划基准频率 + 编号 × 间隔。**电台**：信道编辑器中的 *Trunked* 行（Off/Group/All groups），以及 NXDN VFO 快捷菜单中的第 9 个 *Trunk* 磁贴（`?` 未注册，`*` 在语音信道上）。**网页 CPS**：Trunked、All groups、计划基准和间隔。主机测试（CAC 和 Long CAC、注册、请求、队列、拒绝、授权、UI 流程）。CAC 编码与 DSD-FME 相同；Long CAC 和消息格式依据 SDRTrunk。**未在真实 NEXEDGE/Type-C 站点测试**：仅限授权系统使用。详见补丁中的 `docs/spec/nxdn-trunking.md` |
| NXDN TX | KN4SWB 的服务监测仪在 441.1125 MHz 测得 FSK 误差 19.3%、符号偏差 993 Hz（标称 1050 Hz）。**全呼已移植：** 没有通话组的信道现在发送全呼目标（`e6c105f`，NXDN 引擎中的 `fix_dst()`，含主机测试）。**40 Hz 不可移植：** 候选修复（`d30230a`，旧系列平坦音频抽头上的 `.flat_tx_hpf_hz = 40`）在本构建中没有对应物——NXDN TX 走 HR_C7000 原生 4FSK 引擎，TX RAM 承载的是符号而不是音频，因此没有需要预补偿的高通（`3e83541`，记录于 `docs/spec/nxdn.md`）。增益和偏差未改动。KN4SWB 复测待完成 |
| 每信道模式 | 每个信道的 **Mode** 行支持 FM、AM、DMR、P25、NXDN 4800、NXDN 9600、YSF、M17 和 D-STAR。 |
| AM | 独立的 AM 信道类型，仅 RX，可在接收机调谐的任何频率使用（例如航空波段） |
| 扩展接收 | 默认开启。仅在 TX 频段之外接收 |
| 数字监听（DMon） | 在 P25 和 NXDN 中：可收听信道上任何组、NAC 或 RAN 的通话。弹窗跟随电台发布的状态；`uiFlowTest` 会走真实的电台→UI 顺序 |
| AES-256 DMR | Motorola 格式（FID `0x10`、ALG `0x25`、密钥 ID 1–255）。根据 [`01da5d26` 的空口测试](https://github.com/donttellmeimcute/DM32-nxdn-p25/issues/40#issuecomment-7021512953)，在组呼、单工和中继场景下与原厂 DM-32UV 双向兼容 |
| AES-256 P25 | TIA-102.AAAD-A 格式（ALGID `0x84`、16 位 KID）。在参考密钥和 MI 下，密钥流与 OP25 一致。**未对 Motorola 或其他品牌测试** |
| AES-256 NXDN | NXDN TS 1-D 标准格式（cipher 3、KID 0-63、VCALL_IV）。与标准中的 32 个测试向量逐位一致。迟到入网：从下一会话开始解密（最多 1.3 s）。**未对 Icom 或 Kenwood 测试** |
| DMR Tier III | 移动台，默认开启（`CONFIG_DMR_TRUNK`、`CONFIG_DMR_TRUNK_TX`）：控制信道、注册、组呼和私呼、短数据（RadioFoundry）。未在真实系统测试 |
| P25 集群 | Phase 1，默认开启（`CONFIG_P25_TRUNK`）：控制信道、呼叫跟随和**集群 TX**（注册、归属登记、按 PTT 请求语音信道），前提是信道允许 TX、有单元 ID 和 TG，且系统不是*只监听*（RadioFoundry）。未在真实系统测试 |
| Motorola 风格允许发射提示音 | DMR：MOTOTRBO 提示音（四个短音）。P25 和 NXDN：发射前的 ASTRO 25 允许音（三声 910 Hz 哔）。可在 设置 › 声音 › 允许发射提示音 中关闭。NXDN、FM 或 P25 之后的第一次 DMR PTT 不再无声：语音会在第一个语音块恢复到提示音留下的扬声器路径（修复 0043 在更换基础版本时丢失；`3f1c173`，主机测试由 `ambeVoiceTest` 覆盖）。热点唤醒和空口确认仍待 [#62](../../issues/62)；**该首次 PTT 的空口确认待完成** |
| APRS、GPS、热点 | KISS TNC 使用编程线，115200 baud，通过 **工具 → APRS → KISS on USB**。要接收 AX.25，请在 FM 上调谐到配置的 APRS 频率。AFSK TX 将模拟麦克风与音调分离，RX 在离开 APRS 信道前释放音频。已在软件中验证。本构建的实物测试待完成。 |

## 更换基础版本：失去了什么、该怎么办

上一版本（`ce281744`）是在较旧 RadioFoundry 上的一系列补丁。本版本取代它。以下内容暂时失去：

| 之前 | 现在 |
|---|---|
| EEPROM（`0x7C00`）中的四个 AES 密钥，以及字节 `0x32` 中的每信道密钥 | 密钥放在 codeplug（码盘）的密钥环中（网页 CPS，Radio 选项卡）。更新后**重新载入密钥**，并检查使用过 AES 的信道 |
| P25 Phase 2（TDMA） | 不再提供。（P25 集群 TX 已随当前基础回归：见状态表） |
| DMR 每信道 AES-256（字节 `0x32`） | 在编辑器和电台中按信道选择。**电台默认**使用全局隐私设置 |
| 粉色主题、自由文本 DMR 消息 | 粉色主题作为 Kawaii 层回归（`CONFIG_UI_KAWAII`、`7c972f0`）：全 UI 浅粉主题和开机画面。旧系列的自由文本 DMR 消息仍然没有；当前基础带来的是 RadioFoundry 的 DMR SMS/TMS |

在作者的电台上，从上一版本更新保留了信道和校准。请始终保留刷机工具提供的备份。
旧补丁系列仍留在 `integration/radiofoundry/` 和 `docs/` 中作为历史；它已不能构建。

## 热点、中继和其他电台

**TX** 的 NAC/RAN 必须与对方设备一致；Pi-Star 使用 NAC 293 和 RAN 1。NXDN 4800 是 Icom 的 “VN”
（6.25 kHz）。如果热点需要几百 Hz 的偏移，请在 **设置 › 高级 › 频率调整** 中校正电台。

要在不编辑 codeplug 的情况下更改组，请在 P25 或 NXDN 信道上打开 **快捷菜单 › TG**，用键盘或方向键输入 ID；在 YSF 中，**快捷菜单 › Dest** 编辑目标呼号。**快捷菜单 › Code** 根据模式更改 NAC、RAN 或 DG-ID。这些值都是临时的；要保留请使用 **保存信道**。

### 在 DM-32UV 上使用 WIRES-X

在 YSF 信道或 VFO 中打开 **快捷菜单 › 9 WX**。**查找节点** 会询问哪个节点有响应，并显示其已链接的房间。要更换房间，选择 **按 ID 连接**，输入五位数字后按 **OK**。**断开** 请求关闭链路。等节点确认状态后再按 PTT 通话。

对于运行 YSFGateway 的 WPSD 或 Pi-Star 热点，请使用热点的频率、电台的 YSF 呼号，以及热点要求的偏差和 DG-ID 设置。对于传统网关，可以试 **YSF Wide** 和 **DG-ID 00**。要通过 Yaesu 网络的中继器链接，本地节点必须提供无线 WIRES-X。五位 ID 请到你使用的网关或网络列表中查询。本实现涵盖检测、直接连接和断开；无线互操作性仍需用实体电台测试。

### 与原厂固件进行 DMR AES-256

1. 在宝锋 CPS 中打开 **Digital Encrypt Systems**，记下 32 字节的 **AES256** 密钥及其在 **Encryption ID** 列中的编号。使用密钥编辑器中的完整 64 个十六进制字符。CPS 界面可能隐藏前八位。
2. 在网页 CPS 中打开 **Radio → AES-256 Keys**，为 **DMR** 输入相同的值和该**密钥 ID**，并在每个使用它的信道上选择。例如，**No. 1** 行中 **Encryption ID 4** 的密钥必须输入为 **ID 4**。
3. 保存 codeplug，并用相同的组、CC 和时隙测试双向通话。此过程要求两台电台都使用 AES-256。对于 AES-128，在双方选择 **DMR AES-128** 类型并输入 32 位十六进制密钥（[#47](../../issues/47)）。**ARC4** 使用 5 字节 Motorola DMR 密钥（[#28](../../issues/28)）。

原厂备份导入器需要手动重新载入并分配密钥。**Encryption ID** 在 `.data` 文件中的位置仍待确认。[互操作报告与备份格式](../../issues/42)

在 DMR 中，AES 保护语音。SMS/TMS 和 LRRP 数据以明文传输。源和目标 ID（包括通话组）以及作为 GPS Info 发送的位置在信令中仍然可见。[分组数据加密问题跟踪](../../issues/70)。

## 安装

**每个信道选择一个 AES-256 密钥。** 在网页 CPS 的 **Radio → AES-256 Keys** 中载入密钥。
打开一个 DMR、P25 或 NXDN 常规信道，在其 AES-256 字段中选择 ID。
也可以在 DM32 上通过 **信道 → 编辑信道 → AES-256 密钥** 用方向键选择，
并按住 **OK** 保存。每种模式显示各自密钥环中的 ID。DMR 允许 **电台默认**，即使用全局隐私设置。P25 和 NXDN 允许 **Off**。

1. 使用**网页刷机工具**：<https://bh8gcj.github.io/DM32-nxdn-p25/flasher/>（桌面 Chrome/Edge，或支持 Web Serial 的新版 Firefox，需 HTTPS），或从最新 [release](../../releases) 下载无编解码器的 `.bin` 镜像。如需更新的 CI 构建，请从最新 release 下载 `.bin`。
2. 让电台进入更新模式：关机，按住 **PTT + SK1** 同时开机（绿色 LED）。
3. 刷机工具会备份，从你自己的电台（或你选择原厂固件文件）取出 AMBE 编解码器，并与固件一起安装。

**关于 AMBE：** AMBE+2 编解码器（DMR 和 NXDN 语音）属于 DVSI 和宝锋。**本项目不分发它**：发布版和仓库都不包含。它只在你的电台、文件和浏览器之间传递。没有它，FM、AM 和 P25（IMBE 可免费使用）可用；DMR 和 NXDN 需要你电台中的编解码器。

如果你需要原始文件，宝锋提供 [官方 DM-32UV v1.01.048 固件（ZIP）](https://baofeng.s3.amazonaws.com/Baofeng_DM-32UV_Firmware_v1.01.048.zip)，链接自其[下载页面](https://www.baofengradio.com/pages/download)。刷机工具可在原厂固件选择器中识别该 ZIP。本项目不托管单独的 AMBE 下载。[DVSI 公共许可证第 2.3 节](https://www.dvsinc.com/papers/DVSI%20End%20User%20Product%20Liceanse%20Agreement.pdf)要求向第三方分发其软件须获得书面同意；我们没有该许可。

## 实验性 D-STAR DV

在 **信道 → 编辑信道 → 模式** 中选择 **D-STAR**，按住 **OK** 保存。
在 VFO 中可通过 **快捷菜单 → 模式** 选择。在[网页 CPS](https://bh8gcj.github.io/DM32-nxdn-p25/flasher/codeplug/)中，
打开信道，在 **模式** 中选择 **D-STAR**，然后写入 codeplug。对于 NXDN，编辑器的 **速率** 选项可选择
4800 或 9600 bit/s。

在 **设置 → 我的电台 → 电台名称** 中设置呼号。对于外部热点，
在 CPS 的 D-STAR 信道中设置 `RPT1` 和 `RPT2`。如果是单工，RX 和 TX 使用相同频率。
参阅[如何配置 D-STAR 并测试回音](docs/dstar-experimental.md#external-hotspot)。

## 构建

Linux（或 WSL），使用 C-SKY 工具链（`tools/bootstrap_toolchain.sh` 和 `tools/bootstrap_newlib.sh`，见 [docs/build.md](docs/build.md)）：

```sh
python3 tools/build_current.py      # build/current: RadioFoundry e89121e9 + integration/current/*.patch
make -C build/current/tests/host voiceCipherTest nxdnEngineTestAes p25EngineTestAes
```

镜像写入 `build/current/build/dm32/rfoundry_dm32.bin`。加密细节：`build/current` 树中的 `docs/spec/air-encryption.md`。

刷机工具提供 **Full**、**Multimode**（FM、DMR、P25、NXDN 和 YSF）和 **DMR + FM**。三种都保留 APRS。
要构建其中之一，使用 `--variant full`、`--variant multimode` 或 `--variant dmr-fm`。精简变体
写入 `build/current/build/dm32-<variant>/rfoundry_dm32.bin`。

自定义组合时，对你想要省略的模块重复 `--without`。例如，
`python3 tools/build_current.py --without m17 --without dstar`。可用模块通过 `--help` 显示。
省略 P25 时也会省略 D-STAR。省略 P25、NXDN 和 YSF 时也会省略 M17。
MDC-1200 使用 APRS AFSK 调制器，禁用 APRS 时会被省略。
在刷机工具中用 **使用我自己的固件构建** 安装镜像。

DM-32UV 默认构建会关闭 HTTP 状态服务器和 DMR SFR 中继，以回收 RAM。

刷机工具提供的版本包含 220–230 MHz 台架发射，通过窄带 FM 手动 PTT 使用。
固件限制驱动并检查锁相环锁定。测量 RF 输出时使用 50 Ω 假负载。
本地 `--bench-tx-1p25m` 选项会生成带台架名称的镜像，位于
`build/current/build/dm32-bench-1p25m/rfoundry_dm32.bin`。
在该频段，功放（PA）超出出厂校准范围。在墨西哥，CNAF 将 220–225 MHz 分配给业余业务，
225 MHz 起分配给固定和移动业务。[国家频率分配表](https://www.ift.org.mx/sites/default/files/c-erro-06-cnaf_06-22_version_accesible.pdf)

如果使用 `--tree`，首次请选择专用空目录。在该目录重新构建时，
工具会重置基础提交并删除 `build/` 之外的未跟踪文件。

**自动构建与发布：** 每次提交到 `main` 都会运行主机测试，并在同一发布中发布无编解码器
变体、其清单和 `SHA256SUMS`。工作流使用 C-SKY 源码和工具链。

## Fork 与上游

本 fork 由 [BH8GCJ](https://github.com/BH8GCJ) 维护。上游项目：[donttellmeimcute/DM32-nxdn-p25](https://github.com/donttellmeimcute/DM32-nxdn-p25)，原作者 **lyra XE1POC**。

### 本 fork 在上游基础上新增

- 中文与英文同在一个镜像里，不设默认语言：电台开机为英文，在 设置 > 显示 > 语言 里选择中文。
- 信道名、联系人和自由文本可用的拼音输入法：老式手机键盘输入拼音，候选行显示在提示行上方，字库覆盖 2500 常用字
  以及界面用到的字。
- 可在电台里直接输入的 APRS 频率：设置 > APRS > 使用自定义 APRS 频率，把区域行换成手输的业余频段频率。
- 数字字体的 0 带斜线、中文字形对齐英文基线、状态栏不再显示明文语音的小方块。

固件自由且开源（GPL-3.0-or-later）。AMBE 不在此分发，仍来自你自己的电台。

## 致谢与许可

- **Open25-DM32** 原始项目：tylerwatt12（KD8ZMM）。
- **RadioFoundry**：The RadioFoundry Authors（MIT；声明保留在补丁中）。
- 支持 AM 的模式行、扩展接收、P25/NXDN 上的 DMon、DMR/P25/NXDN 上的 AES-256、Motorola 风格允许发射提示音以及
  之前的系列：**lyra XE1POC**。

除非文件另有说明，本项目按 [GPL-3.0-or-later](LICENSE) 分发（RadioFoundry 代码为 MIT）。各来源的出处：[docs/licenses.md](docs/licenses.md)。

## FM 信道上的 MDC-1200 ID

FM 信道可以在发射开始、结束或两者时发送其 4 位十六进制单元 ID，
并可解码收到的 ID（显示在信号强度表下方，然后作为最后听到的 ID）。这些设置
按信道保存（电台上的 ID 类型、发送 ID、本机 ID、解码 ID；网页 CPS 和 CSV 携带相同字段）。它是
叠加在其他补丁之上的三个补丁：`integration/current/mdc1200-ptt-id.patch`、`mdc1200-decode.patch` 和
`mdc1200-editor.patch`（前两个只改固件；第三个只改 `site/`），除非以
`CONFIG_MDC1200=y` 构建，否则关闭。`tools/build_current.py` 默认构建它；`python3 tools/build_current.py --no-mdc1200` 可将其排除。
已在 DM-32UV 上对 Motorola 和 Kenwood 电台测试。

## DM-32UV 上的可选 PIN

在 **设置 → 我的电台** 中，可以分别启用每种保护。两者默认关闭。

- **开机 PIN。** 选择四位数字。电台在开始正常操作前会要求输入。如果你以前使用六位 PIN，更新后仍然有效。更改后，新 PIN 将是四位。
- **CPS 读取 PIN。** 选择六位数字。在兼容的网页编辑器中按 **从电台读取** 时，在电脑上输入。要更改或移除此 PIN，需要在电台上输入当前 PIN。要在保护启用时写入或使用旧 CPS，请从电台解锁编程。
