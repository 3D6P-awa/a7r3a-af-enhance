# ILCE-7RM3A 重定基偏移表（Real/Thumb，签名匹配 + GOT/vtable 重定基）

> 由 A7R3 v3.10 偏移重定基到 ILCE-7RM3A (n15)。
> **T1 更新（离线静态，未接触相机）**：Real 函数仍用 16B 签名匹配；GOT 槽 / vtable 槽 /
> .data 静态实例改用 ELF 重定位表（R_ARM_JUMP_SLOT / RELATIVE）与 vtable 相对法解出，
> 详见 `menu-migration/T1-got-report.md`。`PENDING` 项全部已解。

## 1. Real 函数

| 库 | v3.10 | R3A | 符号 | 置信 | R3A GOT/槽（addon 钩子位置） |
|---|---|---|---|---|---|
| libObj.so | 0084b701 | 0084b7f9 | InfraInput::GetPhy | ok | 0x0121caa8 (LIBOBJ_GET_PHY_GOT) |
| libObj.so | 0084c765 | 0084c85d | InfraInput::GetEv | ok | 0x0121ad44 (LIBOBJ_GET_EV_GOT) |
| libObj.so | 005dbe09 | 005dbe89 | TextSprite::SetString(res) | ok | 0x0121abb4 (LIBOBJ_TEXT_SETSTR_ID_GOT) |
| libObj.so | 005dbfa1 | 005dc021 | TextSprite::SetString(utf8) | ok | — |
| libObj.so | 003cfc4f | 003cfccf | GEN_Icon::setScalingFlag | ok | — |
| libObj.so | 003cfe91 | 003cff11 | GEN_Icon::setImageFilter | ok | — |
| libObj.so | 005c63e5 | 005c5cf1 | ResourceManager::getImageSize | multi10 | — |
| libObj.so | 00798d31 | 00798db1 | getResID | ok | 0x0121a6d8 (LIBOBJ_GET_RESID_GOT) |
| libObj.so | 00798d23 | 00798da3 | RecDtor *(RecordPtr::D1 导出地址)* | ok(dynsym) | 0x0121a634 (LIBOBJ_REC_DTOR_GOT) |
| libObj.so | 008640fd | 008641f5 | ParseRecCntInfoPinCommand | ok | 0x01206274 (LIBOBJ_RECCNT_PARSE_SLOT, vtable) |
| viewUnified2.so | 0056ef3d | 0056f06d | PAS_MenuListTab update *(原 multi2 命中 0x549d6d 为诱饵)* | ok(修正) | 0x008bccc4 (VU2_MLT_UPDATE_SLOT) |
| viewUnified2.so | 0056d71b | 00537bc9 | place_wgt | multi23 | — |
| viewUnified2.so | 0056d5c3 | 0056d6f3 | getCurPageRowCount | ok | — |
| viewUnified2.so | 0056e69b | 0056e7cb | nav row | ok | 0x008bccc8 (VU2_MLT_NAV_SLOT) |
| viewUnified2.so | 0056e653 | 0056e783 | nav cat | ok | 0x008bcccc (VU2_MLT_CAT_SLOT) |
| viewUnified2.so | 00207515 | 00207585 | ViewSettingMenu ~D1 | ok | 0x008639f8 (VU2_VIEW_SETTING_D1_SLOT) |
| viewUnified2.so | 00207581 | 002075f1 | ~D0 *(vtable +0x24 槽内容)* | ok(派生) | 0x008639fc (VU2_VIEW_SETTING_D0_SLOT) |
| viewUnified2.so | 00210b31 | 00210ba1 | onEvent *(vtable +0xec 槽内容)* | ok(派生) | 0x00863ac4 (VU2_VIEW_SETTING_EV_SLOT) |
| viewUnified2.so | 0053be95 | 0053bfc5 | Popup count | ok | — |
| viewUnified2.so | 0057dcc9 | 0057ddf9 | CategorizedItem +1ac | ok | 0x008bf37c (VU2_CAT_UPD_SLOT) |
| viewUnified2.so | 0057d5cd | 0057d6fd | CategorizedItem +1b0 | ok | 0x008bf380 (VU2_CAT_NAV_SLOT) |
| viewUnified2.so | 0053871d | 0053884d | GroupedItem +1ac | ok | 0x008b44d4 (VU2_GRP_UPD_SLOT) |
| viewUnified2.so | 005384f5 | 00538625 | GroupedItem +1b0 | ok | 0x008b44d8 (VU2_GRP_NAV_SLOT) |
| viewUnified2.so | 003ec7b9 | 0015cbb9 | CertificationLogo getter | multi434 | — |
| viewUnified2.so | 0029c411 | 0029c531 | UserGetLayoutMode | ok | 0x008cd24c (VU2_GET_LAYOUT_MODE_GOT) |
| viewUnified2.so | 0017a0b1 | 0017a121 | Level route | ok | 0x0086041c (VU2_LEVEL_ROUTE_SLOT) |
| viewUnified2.so | 001ead39 | 001eada9 | ViewSinglePb DTOR1 *(槽内容与 REAL 断言一致)* | ok(vtable) | 0x00861ad8 (VU2_VSPB_SLOT_DTOR1) |
| viewUnified2.so | 001ead81 | 001eadf1 | DTOR2 *(vtable +0x24 槽内容)* | ok(派生) | 0x00861adc (VU2_VSPB_SLOT_DTOR2) |
| viewUnified2.so | 001f5a7b | 001f5aeb | OPEN *(vtable +0xd4 槽内容)* | ok(派生) | 0x00861b88 (VU2_VSPB_SLOT_OPEN) |
| viewUnified2.so | 001f5b05 | 001f5b75 | CLOSE | ok | 0x00861b8c (VU2_VSPB_SLOT_CLOSE) |
| viewUnified2.so | 001f79bd | 001f7a2d | EXIT | ok | 0x00861b9c (VU2_VSPB_SLOT_EXIT) |
| viewUnified2.so | 003cdc45 | 003cdd65 | GetDispType *(getDisplayTypeOfSinglePb 导出地址)* | ok(dynsym) | 0x008ccb24 (VU2_GET_DISP_TYPE_GOT) |
| viewUnified7.so | 0002a6f9 | 0002a6f9 | ViewWhiteBalance ~D1 | ok | 0x0007dd30 (VU7_VIEW_WB_D1_SLOT) |
| viewUnified7.so | 0002a741 | 0002a741 | ~D0 | ok | 0x0007dd34 (VU7_VIEW_WB_D0_SLOT) |
| viewUnified7.so | 0002d851 | 0002d851 | onEvent | ok | 0x0007ddfc (VU7_VIEW_WB_EV_SLOT) |
| libmpr.so | 0050c675 | 004fd1dd | FeaCore::SendCallback | ok | 0x009f93d0+0x1c (FeaCore vtable slot 7) |
| libmpr.so | 00881889 | 008723f1 | PlayStillSingle | ok | 0x0121b930 (LIBOBJ_PLAY_SINGLE_GOT) |
| libBizFw.so | 00033a29 | 00033a29 | sndAsyncDataflowMsg | ok | — |
| libBizFw.so | 0003a9d1 | 0003a9d1 | AdfCh ctor | ok(dynsym 更正) | — |
| libBizFw.so | 0003a399 | 0003a399 | AdfCh dtor | ok(dynsym 更正) | — |
| libBizFw.so | 0003b29d | 0003b29d | SysSetTable | ok | — |
| libBizFw.so | 0003b3f5 | 0003b3f5 | SysSetPath | ok | — |
| libBizFw.so | 0003b509 | 0003b509 | SysRequest | ok | — |
| libBizFw.so | 0003b62d | 0003b62d | SysSetVolume | ok(dynsym 更正) | — |
| libBizFw.so | 00035ba9 | 00035ba9 | DmmCh ctor | multi2 | — |
| libBizFw.so | 00035b55 | 00035b55 | DmmCh dtor | multi3 | — |
| libBizFw.so | 00035c19 | 00035c19 | alloc | ok | — |
| libBizFw.so | 00035f31 | 00035f31 | open | multi2 | — |
| libBizFw.so | 00036039 | 00036039 | close | ok | — |
| libBizFw.so | 00036131 | 00036131 | free | ok(dynsym 更正) | — |
| libBizFw.so | 0003179d | 0003179d | AvbbcPhycMem ctor | ok | — |
| libBizFw.so | 000315f5 | 000315f5 | getlog | ok | — |
| libBizFw.so | 00031715 | 00031715 | dtor | ok | — |
| libInfraFsys.so | 00017d71 | 00017d71 | Fsys_GetMountDrives | ok | — |
| libInfraFsys.so | 00016af1 | 00016af1 | GetDriveInfoFromPath | ok | — |
| libInfraFsys.so | 00016a11 | 00016a11 | GetDeviceMutexId | ok | — |
| libInfraFsys.so | 00024f09 | 00024f09 | UnlockDevice | ok | — |
| libInfraFsys.so | 0002501d | 0002501d | SetContext | ok | — |
| libInfraFsys.so | 0002033d | 0002033d | PrFILE_fsfirst | ok | — |
| libInfraFsys.so | 00020531 | 00020531 | fsnext | ok | — |
| libInfraFsys.so | 0002cb85 | 0002cb85 | pf2_fopen | ok | — |
| libInfraFsys.so | 0002cc31 | 0002cc31 | pf2_fread | ok | — |
| libInfraFsys.so | 0002c9f9 | 0002c9f9 | pf2_fclose | ok | — |
| viewUnified2.so | 0053c8c5 | 0053c9f5 | PAS_MenuListPopup::openMenuPopup | ok(dynsym) | 0x008cc5bc (VU2_POPUP_OPEN_GOT) |
| libObj.so | 0059feca | 0059ff4a | blx getResID 返回点 | ok(代码窗口) | — |
| viewUnified2.so | 001ae78c | 001ae7fc | blx UserGetLayoutMode 返回点 | ok(代码窗口) | — |

> 变更说明：`PAS_MenuListTab update` 原 `multi2` 结果 0x00549d6d 是诱饵（与真函数共享 24/32 字节），
> 由 vtable +0x1ac 槽内容与 32/32 精确代码比对改判为 **0x0056f06d**。

> **变更说明 2（2026-12-07，V4 对照更正 · libBizFw 4 行）**：`libBizFw.so` 在 R3A 与 v3.10 **同址（位移 0）**，
> 故 R3A 列应恒等于 v3.10 列。原 4 行 `multi` 匹配把该 0 位移破坏掉了：
> `AdfCh ctor` 000371a5→**0003a9d1**、`AdfCh dtor` 0002dcb9→**0003a399**、
> `SysSetVolume` 0003ac11→**0003b62d**、`DmmCh::free` 00035f31→**00036131**
> （其中 `free` 的错值其实是 `DmmCh::open` 的地址，两者被 multi 匹配互换）。
> 证据：直读 `n15_extracted/lib/libBizFw.so` 的 `.dynsym`（Elf32_Sym 16B，STT_FUNC）：
> `_ZN17OBJAVBBCBASECLASS5AdfChC1Et=0x3a9d1`、`…5AdfChD1Ev=0x3a399`、
> `…5AdfCh12SysSetVolumeEhh=0x3b62d`、`…5DmmCh4freeEP18dmm_comp_free_unittt=0x36131`。
> 与开源 v1.32 `tools/verify_matrix.md:34-43`（libBizFw 全 PASS 且 r3==resolved）一致。
> 详见 `menu-migration/V4-integration.md` §4.4。

> **变更说明 3（GetDispType 槽口径）**：本表 §2 用的 `0x008ccb24`（real `0x003cdd65`）是**正确**的；
> 开源 v1.32 判 REJECT 的是它沿用的 P5 旧槽 `0x008CCB1C`（绑 `_ZN18WrapperSettingUtilD2Ev`，钩上必崩）。
> 两条线说的不是同一个槽 —— **禁止回退到 `0x008CCB1C`**。证据见 `menu-migration/V4-integration.md` §4.2。

## 2. 数据指针：GOT / vtable / 静态实例（T1 新增）

| 文件 | 宏 | 库 | v3.10 | R3A | 类型 | 方法 | 置信 |
|---|---|---|---|---|---|---|---|
| core/a7r3_fb.h | `A7R3_LIBOBJ_IOCTL_GOT` | libObj.so | 0121cad0 | 0121cbec | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| core/a7r3_input.c | `LIBOBJ_OSAL_RCV_GOT` | libObj.so | 0121c8c0 | 0121c9d8 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| core/a7r3_input.c | `LIBOBJ_OSAL_FREE_GOT` | libObj.so | 0121c7a8 | 0121c8c0 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| core/a7r3_input.c | `LIBOBJ_OSAL_VALLOC_GOT` | libObj.so | 0121c35c | 0121c474 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| core/a7r3_input.c | `LIBOBJ_OSAL_SND_GOT` | libObj.so | 0121ca94 | 0121cbb0 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| core/a7r3_input.c | `LIBOBJ_GET_PHY_GOT` | libObj.so | 0121c990 | 0121caa8 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| core/a7r3_input.c | `LIBOBJ_GET_EV_GOT` | libObj.so | 0121ac2c | 0121ad44 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_native_tab7.c | `LIBOBJ_TEXT_SETSTR_ID_GOT` | libObj.so | 0121aa9c | 0121abb4 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_dual_hud.c | `LIBOBJ_GET_RESID_GOT` | libObj.so | 0121a5c0 | 0121a6d8 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_dual_hud.c | `LIBOBJ_REC_DTOR_GOT` | libObj.so | 0121a51c | 0121a634 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_shutter_sfx.c | `LIBOBJ_OBJMSG_GETID_GOT` | libObj.so | 0121c040 | 0121c158 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_shutter_sfx.c | `LIBOBJ_OBJMSG_GETPRM_GOT` | libObj.so | 0121b470 | 0121b588 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_shutter_sfx.c | `LIBOBJ_BACKUP_READ_GOT` | libObj.so | 0121c0c0 | 0121c1d8 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_pb_focus.c | `LIBOBJ_PLAY_SINGLE_GOT` | libObj.so | 0121b818 | 0121b930 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_native_tab7.c | `VU2_GET_LAYOUT_MODE_GOT` | viewUnified2.so | 008cd0fc | 008cd24c | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_native_tab7.c | `VU2_POPUP_OPEN_GOT` | viewUnified2.so | 008cc46c | 008cc5bc | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_pb_focus.c | `VU2_GET_DISP_TYPE_GOT` | viewUnified2.so | 008cc9d4 | 008ccb24 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_shutter_sfx.c | `FSYS_TNTFS_FOPEN_GOT` | libInfraFsys.so | 0006b698 | 0006b698 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_shutter_sfx.c | `FSYS_TNTFS_FREAD_GOT` | libInfraFsys.so | 0006b8b8 | 0006b8b8 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_shutter_sfx.c | `FSYS_TNTFS_FCLOSE_GOT` | libInfraFsys.so | 0006b7e4 | 0006b7e4 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_shutter_sfx.c | `FSYS_TNTFS_OPENDIR_GOT` | libInfraFsys.so | 0006bf0c | 0006bf0c | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_shutter_sfx.c | `FSYS_TNTFS_READDIR_GOT` | libInfraFsys.so | 0006b914 | 0006b914 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| modules/a7r3_shutter_sfx.c | `FSYS_TNTFS_CLOSEDIR_GOT` | libInfraFsys.so | 0006b9a0 | 0006b9a0 | GOT 槽（.rel.plt JUMP_SLOT） | JUMP_SLOT 同名导入符号 | 高 |
| core/a7r3_input.c | `LIBOBJ_INFRATP_PTR` | libObj.so | 012d4ebc | 012d4fd4 | 静态实例（.bss） | .bss 位移（指针统计 1/1） | 中高 |
| core/a7r3_input.c | `LIBOBJ_INFRAINPUT_PTR` | libObj.so | 012d4ee8 | 012d5000 | 静态实例（.bss） | .bss 位移（指针统计 1/1） | 中高 |
| modules/a7r3_shutter_sfx.c | `LIBOBJ_RECCNT_PARSE_SLOT` | libObj.so | 0120615c | 01206274 | .data.rel.ro 槽 | 指向重定基 real 的唯一指针 + RELATIVE 重定位 | 高 |
| modules/a7r3_menu_touch.c | `VU2_VIEW_SETTING_VPTR` | viewUnified2.so | 00863890 | 008639d8 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_VIEW_SETTING_D1_SLOT` | viewUnified2.so | 008638b0 | 008639f8 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_VIEW_SETTING_D0_SLOT` | viewUnified2.so | 008638b4 | 008639fc | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_VIEW_SETTING_EV_SLOT` | viewUnified2.so | 0086397c | 00863ac4 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_MLT_VPTR` | viewUnified2.so | 008bc9d0 | 008bcb18 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_native_tab7.c | `VU2_MLT_UPDATE_SLOT` | viewUnified2.so | 008bcb7c | 008bccc4 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_MLT_NAV_SLOT` | viewUnified2.so | 008bcb80 | 008bccc8 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_MLT_CAT_SLOT` | viewUnified2.so | 008bcb84 | 008bcccc | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_CAT_VPTR` | viewUnified2.so | 008bf088 | 008bf1d0 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_CAT_UPD_SLOT` | viewUnified2.so | 008bf234 | 008bf37c | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_CAT_NAV_SLOT` | viewUnified2.so | 008bf238 | 008bf380 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_GRP_VPTR` | viewUnified2.so | 008b41e0 | 008b4328 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_GRP_UPD_SLOT` | viewUnified2.so | 008b438c | 008b44d4 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_GRP_NAV_SLOT` | viewUnified2.so | 008b4390 | 008b44d8 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_menu_touch.c | `VU2_BELT_VPTR` | viewUnified2.so | 008b3ad0 | 008b3c18 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_native_tab7.c | `VU2_PROC_MGR_VPTR` | viewUnified2.so | 00867ae0 | 00867c28 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| legacy/a7r3_entry_cert.c | `VU2_CERT_VPTR` | viewUnified2.so | 0088d850 | 0088d998 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_dual_hud.c | `VU2_LEVEL_ROUTE_SLOT` | viewUnified2.so | 008602d4 | 0086041c | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_pb_focus.c | `VU2_VSPB_SLOT_DTOR1` | viewUnified2.so | 00861990 | 00861ad8 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_pb_focus.c | `VU2_VSPB_SLOT_DTOR2` | viewUnified2.so | 00861994 | 00861adc | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_pb_focus.c | `VU2_VSPB_SLOT_OPEN` | viewUnified2.so | 00861a40 | 00861b88 | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_pb_focus.c | `VU2_VSPB_SLOT_CLOSE` | viewUnified2.so | 00861a44 | 00861b8c | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_pb_focus.c | `VU2_VSPB_SLOT_EXIT` | viewUnified2.so | 00861a54 | 00861b9c | vtable 基址/槽（.data.rel.ro） | .data.rel.ro 位移 + vtable 相对法 | 高 |
| modules/a7r3_native_tab7.c | `VU2_MENU_ROOT_OFF` | viewUnified2.so | 00a51c60 | 00a51db0 | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| modules/a7r3_native_tab7.c | `VU2_PROC_MGR_GUARD` | viewUnified2.so | 00a48b0c | 00a48c5c | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| modules/a7r3_native_tab7.c | `VU2_PROC_MGR_INST` | viewUnified2.so | 00a48b10 | 00a48c60 | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| legacy/a7r3_entry_cert.c | `VU2_PROC_MGR_GUARD` | viewUnified2.so | 00a48b0c | 00a48c5c | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| legacy/a7r3_entry_cert.c | `VU2_PROC_MGR_INST` | viewUnified2.so | 00a48b10 | 00a48c60 | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| legacy/a7r3_entry_cert.c | `VU2_CERT_GUARD` | viewUnified2.so | 00a6f380 | 00a6f4d0 | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| legacy/a7r3_entry_cert.c | `VU2_CERT_INST` | viewUnified2.so | 00a6f384 | 00a6f4d4 | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| modules/a7r3_menu_touch.c | `VU2_CAUTION_WORD_OFF` | viewUnified2.so | 00a6cd2c | 00a6ce7c | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| modules/a7r3_pb_focus.c | `VU2_CUR_PB_BASE_OFF` | viewUnified2.so | 00a6cd2c | 00a6ce7c | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| modules/a7r3_pb_focus.c | `VU2_ENLARGE_OPEN_OFF` | viewUnified2.so | 00a6cd36 | 00a6ce86 | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| modules/a7r3_pb_focus.c | `VU2_MOVIE_PB_OFF` | viewUnified2.so | 00a6cd53 | 00a6cea3 | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| modules/a7r3_pb_focus.c | `VU2_GROUP_PB_STAT_OFF` | viewUnified2.so | 00a6e1e8 | 00a6e338 | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| modules/a7r3_pb_focus.c | `VU2_CONT_PB_GRP_OFF` | viewUnified2.so | 00a6e1e9 | 00a6e339 | 静态实例（.bss） | .bss 位移（指针统计 1320/1320） | 中高 |
| modules/a7r3_pb_focus.c | `MPR_FEACORE_PTR_OFF` | libmpr.so | 00874b4c | 008656b4 | .text 字面量池 | 字面量池锚点 + 池内差值签名 | 高 |
| modules/a7r3_pb_focus.c | `MPR_FEACORE_VPTR_OFF` | libmpr.so | 00a0af20 | 009f93d0 | .rodata vtable | 唯一"重定基 real 落在 slot+0x1c"的 .rodata 表 | 高 |
| modules/a7r3_dual_hud.c | `LIBOBJ_PARSER_CALL_RET` | libObj.so | 0059feca | 0059ff4a | 代码地址（返回点校验） | 唯一 16B 代码窗口锚点 | 高 |
| modules/a7r3_dual_hud.c | `VU2_GATE1_CALL_RET` | viewUnified2.so | 001ae78c | 001ae7fc | 代码地址（返回点校验） | 唯一 16B 代码窗口锚点 | 高 |

### 2.1 库节区位移（R3A − v3.10）

| 库 | .text | .data.rel.ro | .got | .data | .bss |
|---|---|---|---|---|---|
| libObj.so | +0x80 | +0xe8 | +0x118 | +0x118 | +0x118 |
| viewUnified2.so | +0x48 | +0x148 | +0x150 | +0x150 | +0x150 |
| viewUnified7.so | 0 | 0 | 0 | 0 | 0 |
| libmpr.so | −0x1450 | —（无此节） | −0x12020 | −0x12000 | −0x12000 |
| libInfraFsys.so / libBizFw.so / libbackup.so | 0 | 0 | 0 | 0 | 0 |

**这些位移不能逐个套用**：libObj 的 `.got` 多了一条 JUMP_SLOT（尺寸 +4），因此
`ioctl` / `osal_snd_msg` 两个槽相对其它槽再多 +4（+0x11c）；`.data.rel.ro` 内容也插入了 0x30 字节，
`LIBOBJ_RECCNT_PARSE_SLOT` 因此是 +0x118 而不是 +0xe8。GOT 槽一律按符号解析，不按位移推算。

## 3. 未解 / 保留项

| 项 | 状态 | 说明 |
|---|---|---|
| `ioctl` 的真实实现地址（libc-2.11.2.so） | NOTFOUND | 两个固件树的 `lib/` 内都没有 libc 二进制，离线无法给出 real。**GOT 槽已解**（0x0121cbec），钩子代码只用 `orig` 做 `libc_lo..libc_lo+0x200000` 区间校验，不需要精确值。 |
| `ResourceManager::getImageSize` 0x005c5cf1 | 低（multi10） | Real 函数签名多命中，属 T-其它范围，本期未改。 |
| `CertificationLogo getter` 0x0015cbb9 | 低（multi434） | 原表可疑值。v3.10 的 0x003ec7b9 在镜像中无任何指针引用；CertificationLogo vtable 的 slot+4 是 0x003ec7a5 → R3A 0x003ec8c5（可作候选）。legacy 入口，本期未改。 |
| `VU2_CERT_GETTER` / `VU2_CERT_*` | 部分 | 数据地址已重定基（见 §2），getter 本身如上待定。 |
| AF 模块 `af_detect_int8.c` 的 GOT_PE/OM/AP | 不在范围 | 按任务约定本期不启用 AF。 |
