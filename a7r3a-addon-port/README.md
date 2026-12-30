# A7R3 拓展菜单 → A7R3A 移植包（纯 RAM，离线重定基）

> 上游：[Kevin2651486613/a7r3-ram-extension-menu](https://github.com/Kevin2651486613/a7r3-ram-extension-menu)（MIT）。
> 本包只含重定基偏移表、R3A 资源 payload、加载层配置与构建说明，**不含 Sony 固件/专有二进制**。
> 方法均离线验证；实机部署为后续工作。

## 已完成
- **偏移重定基 58/63**（`FIRMWARE_OFFSETS_R3A.md`，16B 签名匹配，跨 libObj/vu2/vu7/libmpr/libBizFw/libInfraFsys）。
- **dual-HUD payload 重生**：`a7r3_dual_hud_payload.r3a.h`（2380B，R3A viewStlrec.uxc）。
- **加载层配置**（见下）。

## 加载层 R3A 配置（相对上游 deploy_ram.py 的改动）
- `LIBDL_DLOPEN_OFF = 0xBB1`（v3.10 为 0xBC9）
- `LIBDL_DLERROR_OFF = 0xDED`（v3.10 为 0xE05）
- `LIBC_SVC_OFF = 0x24F78`（不变，跨机型同）
- PID 动态 `pidof im.elf`（不硬编码 158/155）
- 型号白名单 += `ILCE-7RM3A`

## 剩余（外部/人工）
- 5 个 NOTFOUND + 若干 multi 匹配：需 xref/甄别（vu2 ~D0/onEvent/DTOR2/OPEN/GetDispType 等）。
- GOT/vtable/全局指针：按 +0x8000 RW 差 + xref 处理。
- **编译 .so**：需 ARMv7 交叉工具链（clang/lld）+ R3A `/lib`（libc-2.11.2 等）：
  `clang --target=armv7a-unknown-linux-gnueabi -mcpu=cortex-a5 -mthumb -shared -ffreestanding -fPIC -Bsymbolic -nostdlib -fuse-ld=lld -T a7r3_addon.ld src/*.c -o addon_r3a.so`（参照上游 tools/build_addon.py）。
- 实机注入验证（纯 RAM，/tmp_bt，拔电池复原）。

## 安全与合规
- 纯 RAM、不落盘；任何闪存写入须备份+单步+可回滚；不碰启动链。
- 只发配方/工具，不发 Sony 固件；逆向仅互操作/安全研究；遵守当地法律。
