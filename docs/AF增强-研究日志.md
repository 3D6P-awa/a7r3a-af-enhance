# Sony A7R3A AF 增强 · 研究日志

> v1.0 · 2026-11-27 · 离线二进制分析 + 桌面推理验证。只发方法/脚本/偏移笔记，不含 Sony 固件。
> 实机部署为后续工作；本文不涉及任何实机事故。

## 0. 结论速览
- AF/AE 的**测量速率由传感器读出决定（R3A≈10/s），软件改不了**；可增强的是"识别质量/跟踪行为/功能面"。
- 低层 DSP 跟踪引擎跨机型共享；差距在 CP 控制层与 AP 功能面 → 增强=参数调优+门控解锁+控制层移植+AP 识别辅助。
- 上机识别辅助用 YOLO/hybrid 模型；**int8 激活量化会杀死小鸟检测**，保鸟需 fp32/weight-int8 或更高分辨率。

## 1. 平台与边界（离线实证）
- A9/A9II/A7R3/A7R3A/A7R4 同 CXD90045；fwtool 公开密钥可解包。
- DSP 跟踪引擎（sa_bayes_tracker/sa_drt/sa_dfdet/sa_seg）跨机型字节级相同。
- 差异：CP 控制层 RTTI（FC_Sync/YcInfo/EyeSelect/ObjTrackParam）与 AP 功能面（TOUCH_TRACKING/REAL_TIME 等 R3A 缺）。
- 硬件天花板：读出速度/PDAF 覆盖/点数不可软件改变。

## 2. AF 可增强分层
| 层 | 内容 | 可行性 |
|---|---|---|
| L0 | 现有 AF 参数调优（驱动速度/灵敏度/追踪定义） | 确定可做 |
| L1 | 门控解锁（已有代码被关） | 中 |
| L2 | AP 识别辅助/存储增量（每 MR 灵敏度等） | RAM 可行 |
| L3 | CP 控制层移植（触摸跟踪/眼选/跟踪区域） | 研究级 |

## 3. 识别模型基准与选型（桌面，真实图）
| 模型 | 鸟 | 猫 | 狗 | 桌面ms | 定位 |
|---|---|---|---|---|---|
| hybrid-7class fp32@640 | 0.69 | 0.94 | 0.96 | 61 | 主（平衡） |
| hybrid wint8@640 | 0.79 | 0.90 | 0.95 | 677 | 精度档 |
| yolo11n/v8n int8@320 | 0.01 | 0.92 | 0.92 | 203 | 帧率档（丢鸟） |
- int8 激活量化是小鸟杀手（640 全int8 鸟仍 0.03）。
- 兼得鸟+帧率：coarse-to-fine / 双速率。

## 4. 速率（原生 vs 识别）
- 原生 AF/AE≈10/s 不变。识别率 A5 估算：主/精度 ~0.5-1fps；帧率 int8@320 ~3-7fps（5fps 可达，2核）。

## 5. 集成（AF 辅助 .so，纯 RAM）
- AF-area ObjMsg：cate 0x3100/mid 0x75af；ctor PLT 0xff7b8、AddParam 0x101540；params 0x969f(33B)/0x9a54/0x9693/0x9a55/0x9a60。
- 加载层 R3A：libdl dlopen 0xBB1/dlerror 0xDED；libc svc 0x24F78；PID 动态。
- af_assist.c：det_worker + af_driver + osd；x/y 偏移 provisional + 运行时自标定。
- **NEON 检测器现状**：af_neon.c 点积内核已接通并编译；interim 线性权重过拟合（整帧背景也触发）→ 不可用；需 YOLO-in-C(NEON) 或训练 CNN 替换。

## 6. 开放问题
- 0x969f 33B 内 x/y 偏移（运行时自标定）。
- fb 物理地址/ioctl GOT 按 R3A 硬件核对。
- 上机检测器：YOLO-in-C(NEON) 权重提取+头解码，或训练小 CNN。
- A5 实机帧率/发热。

## 7. 可复现脚本索引（installer-analysis/ 与 af_assist_prototype/）
- 基准：benchmark_all.py / bird_compare.py / ai_accuracy_demo.py
- 重定基：rebase_offsets.py / rebase_data.py / rebase_vtable.py / apply_rebase.py
- AF 锚点：phase8_afarea_msg.py
- 训练/NEON：train_tiny.py / af_neon.c / af_assist.c
- 构建：zig cc -target arm-linux-gnueabi -mcpu=cortex_a5 -mthumb -shared -ffreestanding -nostdlib

## 8. 安全与合规
- 纯 RAM 不落盘；闪存写入须备份+单步+可回滚；不碰启动链。
- 只发配方/工具不发 Sony 固件；逆向仅互操作/安全研究。
