# Sony A7R3A 类AI识别辅助与 AF 增强 · 公开研究日志

> 版本 v1.0 · 2026-11-27 · 纯离线研究方法学 + 可复现脚本。
> 本仓库只发布原创方法、脚本与笔记，**不含任何 Sony 固件/dump/官方包/专有二进制**。
> 所有结论来自离线二进制分析与桌面推理验证；实机部署为后续工作，本文不涉及。

## 0. 目标与范围
- 在 CXD90045 "Astra" BIONZ X 平台（ILCE-7RM3A 等）上，以**纯 RAM 驻留 .so** 方式叠加"现代检测器→AF-area 驱动+OSD 框"的识别辅助，不写闪存。
- 研究 AF/识别的可增强边界：哪些可软件提升、哪些是硬件天花板。

## 1. 平台关系（离线实证）
- A9/A9II/A7R3/A7R3A/A7R4 同属 CXD90045；fwtool 公开密钥可解包各官方更新器。
- **DSP 跟踪引擎跨机型字节级相同**（sa_bayes_tracker/sa_drt/sa_dfdet/sa_seg）→ 低层跟踪共享。
- 差异在 CP 控制层（RTTI：FC_Sync/YcInfo/EyeSelect/ObjTrackParam 等新增类）与 AP 功能面。
- 命令表：A9⊂R3A（286⊂322）；R4=333。AF-area ObjMsg cate 0x3100/mid 0x75af。
- **硬件天花板**：传感器读出/PDAF 覆盖/点数不可软件改变；原生 AF/AE≈10/s。

## 2. 方法学（可复现）
- 跨机型字符串/RTTI 矩阵、sabin 哈希同一性比对。
- 数字 ID xref 定位 setter（字符串走 resolver，故用 movw/movt 立即数）。
- ObjMsg 构造核实：ctor PLT 0xff7b8、AddParam 0x101540、ParamStd builder。
- 加载层重定基：libdl dlopen/dlerror 偏移按机型；libc svc gadget 跨机型同。
- 模型基准：onnxruntime 桌面推理 + 真实样张（COCO/维基）多物种置信度。

## 3. 模型分类基准（真实图，桌面）
| 类别 | 代表 | 鸟 | 猫 | 狗 | 桌面ms |
|---|---|---|---|---|---|
| 野生fp32(7类) | hybrid-7class@640 | 0.69 | 0.94 | 0.96 | 61 |
| 野生wint8 | hybrid wint8@640 | 0.79 | 0.90 | 0.95 | 677 |
| 通用fp32 | yolov8n@640 | 0.69 | 0.90 | 0.94 | 295 |
| 通用int8@320 | yolo11n/v8n | 0.01 | 0.92 | 0.92 | 203 |
- **int8 激活量化是小鸟杀手**（640 全int8 鸟仍 0.03）；weight-int8（激活fp32）保鸟。
- 选型：主=hybrid fp32@640；精度=hybrid wint8；帧率=int8@320（不保鸟）。

## 4. 速率（原生 vs 识别）
- 原生 AF/AE≈10/s（硬件），不随模型变。
- 识别率 A5 估算：主/精度 ~0.5-1fps；帧率 int8@320 ~3-7fps（5fps 可达，2核）。
- 兼得方案：coarse-to-fine（320 粗检→裁剪→640 精检）/ 双速率。

## 5. 集成与可更换界面
- 纯 RAM .so：det_worker + af_driver + osd + ctrl；/tmp_bt 开关可卸载。
- 可更换界面：native tab7 增"识别辅助"页；模型 .onnx 与 UI assets 放 SD 热加载（换档/换肤）。
- 模块：ui_page.c / ui_assets.c / model_mgr.c（骨架见 tools/ui/）。

## 6. 安全准则（通用）
- **首选纯 RAM，不落盘**；任何闪存写入须先备份、单步、可回滚。
- 不碰启动链；固化选洞须动态验证开机路径（静态零引用≠死代码，_init/dlsym 导出函数危险）。
- 普通用户请勿尝试闪存写入。

## 7. 合规
- 只发配方/工具，不发 Sony 固件；逆向仅用于互操作与安全研究；遵守当地法律。
- 上游项目各自许可证，本仓库不打包。

## 8. 开放问题
- AF-area 0x969f 33B 结构内 x/y 偏移（待离线确认）。
- A5 实机帧率/发热（后续工作）。
- 鸟类小目标：专用 tiny 鸟模型 / 时序融合。

## 9. 拓展菜单 A7R3→A7R3A 移植（a7r3a-addon-port/）
- 上游 Kevin2651486613/a7r3-ram-extension-menu（MIT）。
- 偏移重定基 58/63（FIRMWARE_OFFSETS_R3A.md）；dual-HUD payload 重生（2380B）；加载层 libdl 0xBB1/0xDED、PID 动态、白名单+7RM3A。
- 剩余：个别 multi 甄别 + fb PA/ioctl GOT 硬件核对 + 实机（后续）。.so 已离线编译（zig，ARM32，1.37MB），含 Sony 派生 payload 不发布。

## 10. AF 辅助 .so 骨架（tools/af/af_assist.c）
- 纯 RAM：det_worker（**NEON tiny 模型已接入** af_neon.c，点积+scalar 回退；interim 线性权重过拟合中心裁剪，整帧判别待训练 CNN）+ af_driver（ObjMsg cate 0x3100/mid 0x75af + 0x969f 33B）+ osd。
- NEON 集成路径已验证：ARM .so 编译 + 桌面 scalar 测试；tiny_weights.h 为 numpy 训练（可发布）。
- x/y 偏移 provisional，由 af_calibrate 运行时自标定锁定；fb PA 待 R3A 硬件核对。
- zig 交叉编译 af_assist_r3a.so（ARM32）。不含 Sony 代码，可发布。
