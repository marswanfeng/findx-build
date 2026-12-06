# 进度与失败记录

## 目标
OPPO Find X（PAFM00）跑 Android 15（LineageOS 22.2），以此为基础再谈更高版本。

## 已完成

- [x] GPT 扩容：`system` 10 GiB、`system_old` 4.5 GiB、`userdata` 98 GiB（明文 f2fs）
- [x] 内核源码可编译：`findx-dev/android_kernel_oppo_sdm845` @ lineage-22.2 → `Image.gz-dtb`（4.9.337-perf，含 `sofeg02` 面板、`oppo_motor`、`oplus` 驱动）
- [x] CI 流水线：GitHub Actions 12 分钟出内核；产物 sha256 与 API digest 一致
- [x] 日志通道：`/dev/frp` 裸分区写入（不依赖文件系统），实测抓到 2,083 行完整内核日志
- [x] 自恢复：`/dev/misc` 写 BCB `bootonce-bootloader` + 看门狗硬重启，失败后自动进 fastboot
- [x] 离线工具：`ext4img.py`（读 system.img 不挂载）、`mkboot.py`（boot 头解析/重打包）、`parse2.py`（kmsg 前缀剥离）

## 卡点（M1）

CI 内核 + 原厂 ramdisk + 原厂 cmdline 刷入 → **14 秒回 fastboot**；已排除：

| 变量 | 结果 |
|---|---|
| CI 内核 + `Image.gz-dtb`（含 base dtb） | 14–16 s 回 fastboot |
| dtbo 分区塞 base dtb | 失败（用法错误） |
| dtbo 分区全零 | 仍 14 s → 不是"缺 overlay" |
| 原厂内核 + 他们的 dtbo | 14 s（有混淆） |

**结论待定**：需用官方 `sdm845-v2.1-mtp-overlay-17107.dtbo` 组 dtbo 分区后再试一次。

## 下一步

1. CI 产出 overlay `.dtbo` → `ci_assemble.py dtbo` 组 `dtbo.img`
2. `ci_assemble.py boot` 用官方 cmdline 组 `boot.img`
3. 刷入，60 s 内看 `adb devices`
4. 通过 → 拉整树编 `systemimage`（M2）；不通过 → 转手写设备树

## 回滚

| 资源 | 路径 |
|---|---|
| ColorOS 11 + Magisk | `boot_old_sys.img` |
| 原厂 dtbo / vendor / boot | 9008 线刷包里 `images/` |
| GPT 备份 | `gpt_main4k.bin` / `gpt_bak4k.bin` |
