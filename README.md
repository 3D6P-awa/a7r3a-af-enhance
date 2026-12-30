# Sony A7R3A AF Enhancement Hypothesis — Research Notes & Offline Verification / AF 增强假设

**English summary** — A research archive testing the A7R3A AF enhancement hypothesis: which AF/AE limits are hardware-fixed (measurement rate, PDAF coverage), what software can improve, and how recognition assist (YOLO/NEON), AF-area messages and the R3→R3A RAM menu port could be integrated. It contains research logs, an AF-assist `.so` skeleton and offline build/verification tools. All results are offline; no real-camera deployment is claimed and no Sony firmware is included. License: non-commercial research only.

**中文摘要** — 本项目是 A7R3A AF 增强假设的研究归档：AF/AE 测量速率、PDAF 覆盖等哪些是硬件上限，软件能增强哪些，以及识别辅助（YOLO/NEON）、AF-area 消息与 R3→R3A 纯 RAM 扩展菜单移植如何接入。仓库含研究日志、AF 辅助 `.so` 骨架和离线构建/校验工具；全部为离线分析，未声称真机部署，也不含 Sony 固件。许可：仅限非商业研究。

> 原 `A7R3A-AF-` 仓库中与 **AF 增强 / 识别辅助 / 扩展菜单移植** 相关内容的独立归档（v1.0，2026-11-27）。
> 本仓库只包含原创方法、脚本、偏移笔记与离线验证记录；**不包含 Sony 固件、固件 dump、官方更新包、专有二进制或大段反编译代码**。
>
> **版权与许可**：原创内容版权 © 2026 3D6P-awa（A7R3A Research Contributors），采用《A7R3A 研究非商业许可 v1.0》（见 [LICENSE](LICENSE)）：仅限个人学习、非商业研究与非营利教学；**未经书面许可禁止商用、倒卖、转售、付费再分发、付费墙/会员分发及打包销售**（商业授权请联系 GitHub @3D6P-awa）。上游/第三方内容遵循各自许可证。

---

## 1. 研究问题

面向 Sony A7R3A（ILCE-7RM3A，CXD90045 "Astra" / BIONZ X），研究 AF 链路中**哪些能靠软件增强、哪些是硬件天花板**，并提出一条不落盘（纯 RAM）的识别辅助路线。

核心判断（`docs/AF增强-研究日志.md`、`docs/AF识别辅助-公开研究日志.md`）：

- **AF/AE 的测量速率由传感器读出决定（R3A ≈ 10/s），软件改不了**；可增强的是**识别质量 / 跟踪行为 / 功能面**。
- 低层 DSP 跟踪引擎（`sa_bayes_tracker` / `sa_drt` / `sa_dfdet` / `sa_seg`）跨机型字节级相同；机型差异在 **CP 控制层**（RTTI：`FC_Sync` / `YcInfo` / `EyeSelect` / `ObjTrackParam` 等）与 **AP 功能面**。
- 增强路线 = **参数调优 + 门控解锁 + 控制层移植 + AP 识别辅助**。
- 上机识别辅助要保小鸟：**int8 激活量化会杀死小鸟检测**，需 fp32 / weight-int8 或更高分辨率、或 coarse-to-fine 双速率。

---

## 2. AF 可增强分层

| 层 | 内容 | 可行性 |
|---|---|---|
| L0 | 现有 AF 参数调优（驱动速度 / 灵敏度 / 追踪定义） | 确定可做 |
| L1 | 门控解锁（已有代码被关） | 中 |
| L2 | AP 识别辅助 / 存储增量（每 MR 灵敏度等） | RAM 可行 |
| L3 | CP 控制层移植（触摸跟踪 / 眼选 / 跟踪区域） | 研究级 |

> 硬件天花板：传感器读出 / PDAF 覆盖 / 点数不可软件改变。识别精度本身在 DSP 算法里，免代码只能调“行为参数”（灵敏度/速度/优先）。

---

## 3. 识别模型选型（桌面推理，真实图）

| 模型 | 鸟 | 猫 | 狗 | 桌面 ms | 定位 |
|---|---:|---:|---:|---:|---|
| hybrid-7class fp32@640 | 0.69 | 0.94 | 0.96 | 61 | 主（平衡） |
| hybrid wint8@640 | 0.79 | 0.90 | 0.95 | 677 | 精度档 |
| yolov8n fp32@640 | 0.69 | 0.90 | 0.94 | 295 | 通用 fp32 |
| yolo11n/v8n int8@320 | 0.01 | 0.92 | 0.92 | 203 | 帧率档（丢鸟） |

- **int8 激活量化是小鸟杀手**（640 全 int8 鸟仍 0.03）；weight-int8（激活 fp32）保鸟。
- 识别率（A5 估算）：主/精度档 ~0.5–1 fps；帧率档 int8@320 ~3–7 fps（2 核）。
- 兼得方案：coarse-to-fine（320 粗检 → 裁剪 → 640 精检）/ 双速率。

---

## 4. 识别辅助 `.so` 方案（纯 RAM）

- 结构：`det_worker + af_driver + osd + ctrl`，放 `/tmp_bt`，可卸载；不写 Flash。
- AF-area `ObjMsg`：**cate 0x3100 / mid 0x75af**；构造器 PLT `0xff7b8`、`AddParam` `0x101540`、`ParamStd` builder。`0x969f` 为 33 B 参数块（x/y 偏移 provisional，运行时自标定）。
- 加载层 R3A：`libdl dlopen 0xBB1 / dlerror 0xDED`、`libc svc 0x24F78`、PID 动态获取、型号白名单含 `ILCE-7RM3A`。
- **当前状态（研究中，未实机验证）**：
  - `af_neon.c` 点积内核已接通并编译（ARM .so + 桌面 scalar 测试）；
  - interim 线性权重过拟合（整帧背景也触发）→ **不可用**，需 YOLO-in-C(NEON) 或训练小 CNN 替换；
  - 可更换界面：native tab7 增“识别辅助”页；模型 `.onnx` 与 UI assets 放 SD 热加载（骨架见 `tools/ui/`）。
- **本仓库不含最终可用的 AF 增强 `.so`，也未在真机部署验证。**

---

## 5. 仓库内容

```
README.md
LICENSE / NOTICE / DISCLAIMER.md
docs/
  AF增强-研究日志.md                 # 主研究日志 v1.0（结论、分层、模型、集成、开放问题）
  AF识别辅助-公开研究日志.md         # 识别辅助方法学、ObjMsg、模型基准、UI/加载层
  固化操作守则v1.1.txt               # 任何固件刷写前必读的安全守则
  发布前检查.md
tools/
  af/                               # AF 辅助 .so 骨架与 NEON/YOLO 工具
    af_assist.c  af_conv_neon.c  af_neon.c
    cmp_mid.py   extract_yolo.py gen_graph_h.py
    tiny_weights.h  yolo_run.c
  ui/af_assist_ui.h                 # 可更换 UI 骨架
a7r3a-addon-port/                   # A7R3 → A7R3A 扩展菜单移植（纯 RAM）
  README.md
  FIRMWARE_OFFSETS_R3A.md           # 重定基偏移表（58/63）
  tools/gen_dual_hud_payload.py
  tools/build_addon_r3a.py          # 离线构建（白名单 + 预处理只读断言）
  tools/verify_addon_r3a.py         # ELF32 七道门校验
images/                             # 研究配图
```

### 5.1 `a7r3a-addon-port/` 摘要

- 上游：[Kevin2651486613/a7r3-ram-extension-menu](https://github.com/Kevin2651486613/a7r3-ram-extension-menu)（MIT）。
- 已完成/记录：偏移重定基 **58/63**（16 B 签名匹配，跨 `libObj/vu2/vu7/libmpr/libBizFw/libInfraFsys`）；dual-HUD payload 重生（2380 B）；加载层配置（libdl / libc / PID 动态 / 白名单）。
- 剩余：5 个 NOTFOUND + 若干 multi 匹配甄别、GOT/vtable/全局指针按 +0x8000 RW 差处理、ARMv7 编译、实机注入验证。
- **只发配方/工具，不含 Sony 固件；含 Sony 派生 payload 的 `.so`（1.37 MB）不发布。** 构建 `.so` 需要本地上游工程、ARMv7 交叉工具链与 R3A `/lib`（不随本仓库提供）。

### 5.2 新增的离线构建 / 校验工具

`a7r3a-addon-port/tools/build_addon_r3a.py`（**不接触相机**，只读本地源码/本地固件库并写本地 `.so`）：

```bash
python tools/build_addon_r3a.py                 # 默认产物
python tools/build_addon_r3a.py --out X.so      # 输出到别处（复现检查）
python tools/build_addon_r3a.py --check-only    # 只做安全断言，不构建
python tools/build_addon_r3a.py --skip-backup
```

安全约束：编译集为硬编码白名单（不含 `modules/af_*.c` 与 `legacy/`，它们会以写方式打开 `/dev/mem`）；每个源文件先用真 C 预处理器按 `-DA7R3_FB_READONLY=1` 处理，再在**预处理后的文本**里断言无 `PROT_WRITE | O_RDWR | 0x101002`，命中即硬失败。

`a7r3a-addon-port/tools/verify_addon_r3a.py`（离线 ELF32 七道门）：

```bash
python tools/verify_addon_r3a.py                  # 校验随仓库 .so
python tools/verify_addon_r3a.py --so X.so        # 校验指定 .so
python tools/verify_addon_r3a.py --repro          # 另做两次重建并逐字节比较
```

校验：ELF32 LE ET_DYN EM_ARM(40) EABI5；`DT_NEEDED` 含 `libc.so.6`/`libpthread.so.0`（`libdl.so.2` 可选）；禁止 `DT_RELCOUNT`（glibc 2.11.2 BIND_NOW 崩溃）；UND 符号必须在 R3A donor libs 导出集内；大小 < 4 MiB；无 `DT_TEXTREL`；报告 `.text/.data/.bss` 大小。

> 这两个脚本依赖上游扩展菜单工程与合法获取的固件库；本仓库只提供脚本与说明，不提供 Sony 固件。

---

## 6. 快速阅读 / 上手

1. `docs/AF增强-研究日志.md`（先看 §0 结论速览、§2 分层、§3 模型）。
2. `docs/AF识别辅助-公开研究日志.md`（§5 集成、§9 扩展菜单移植、§10 AF 辅助 `.so`）。
3. `a7r3a-addon-port/README.md` + `FIRMWARE_OFFSETS_R3A.md`（扩展菜单移植现状与偏移表）。
4. 需要构建/校验时，用上面的 `build_addon_r3a.py` / `verify_addon_r3a.py`（`--check-only` 可先跑安全断言）。

NEON 交叉编译（研究日志 §7 的口径）：

```bash
zig cc -target arm-linux-gnueabi -mcpu=cortex_a5 -mthumb -shared -ffreestanding -nostdlib ...
```

---

## 7. 状态与边界

- 全部为**离线二进制分析 + 桌面推理验证**；**未做真机部署**，不构成任何已完成的 AF 增强产品。
- 任何上机尝试请遵守 `docs/固化操作守则v1.1.txt`：**首选纯 RAM、不落盘**，不碰启动链；闪存写入必须备份 + 单步 + 可回滚。
- 早期“线性 tiny 模型”不可用，勿直接拿它上机。
- 后续更完整的识别链逆向见 `3D6P-awa/a7r3a-aed-dsp-re`；鸟眼识别训练与 C1 真机部署见 `3D6P-awa/a7r3a-bird-eye`。

---

## 8. 许可与合规

- 原创内容版权 © 2026 3D6P-awa（A7R3A Research Contributors），采用 **《A7R3A 研究非商业许可 v1.0》**（见 [LICENSE](LICENSE)）：仅限个人学习、非商业研究与非营利教学；**未经书面许可，禁止商用、倒卖、转售、付费再分发、付费墙/会员分发、打包销售或以任何方式收费提供**（商业授权请联系 GitHub @3D6P-awa）。
- 上游项目与第三方素材遵循各自许可证（见 `NOTICE`、`DISCLAIMER.md`）；其中 `a7r3a-addon-port/` 源自 `Kevin2651486613/a7r3-ram-extension-menu`（MIT），其衍生部分仍适用 MIT。
- Sony 固件版权归 Sony 所有；本仓库不分发固件/dump/官方包。逆向工程仅用于互操作性与安全研究，请遵守所在地法律法规。
