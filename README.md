# findx-build

OPPO Find X（PAFM00 / SDM845 / A-only）移植 **LineageOS 22.2（Android 15）** 的编译与调试工作区。

本仓库只放 **CI 编译配置 / 工具脚本 / 调试记录**，不放任何厂商闭源 blob 与官方固件镜像。
系统源码在 `findx-dev` 的三个仓库中（device / kernel / vendor），本仓库通过 `local_manifests` 引用它们。

## 设备信息

| 项 | 值 |
|---|---|
| 型号 | OPPO Find X（PAFM00） |
| SoC | Qualcomm SDM845 v2.1 |
| 平台 DTB | `sdm845-v2.1-17107` |
| 出厂内核 | Linux 4.9.227-perf+（clang 10.0.7） |
| 分区布局 | A-only，`boot` / `dtbo` / `system` / `vendor` / `odm` 独立分区 |
| 屏幕 | 三星 `sofeg02` FHD+ DSC cmd panel（`dsi_oppo17107_samsung_sofeg02_fhd_dsc_cmd`） |
| 特色硬件 | 双轨式升降摄像头（`oppo_drv8834` + `oppo_motor`） |
| bootloader | 已解锁（`DEVICE STATE - unlocked`） |

## 目录

```
.github/workflows/build-kernel.yml   # GitHub Actions：编内核 + dtbo overlay
local_manifests/findx.xml            # repo sync 用的本地清单（引用 findx-dev 三仓库）
tools/mkboot.py                      # Android boot image 解析/重打包
tools/build_dtbo.py                  # 组 DTBO 分区镜像
tools/ci_assemble.py                 # 把 CI 产物拼成 dtbo.img / boot.img
tools/parse2.py                      # 解析 /dev/frp 里抓到的内核日志
tools/ext4img.py                     # 离线读 ext4 镜像（不挂载）
docs/STATUS.md                       # 进度、失败记录、已知坑
```

## 编译内核与 dtbo

网页操作：Actions → `build-kernel` → Run workflow，约 12 分钟，产物 `findx-dt`。

本地：

```bash
repo init -u https://github.com/LineageOS/android.git -b lineage-22.2 --depth=1 --git-lfs
mkdir -p .repo/local_manifests && cp local_manifests/findx.xml .repo/local_manifests/
repo sync -c -j$(nproc) --force-sync --no-clone-bundle --no-tags
source build/envsetup.sh
breakfast findx
mka bootimage dtboimage -j$(nproc)
```

## 拼镜像（CI 产物 → 可刷文件）

```bash
# overlay -> dtbo 分区镜像
python tools/ci_assemble.py dtbo dtbo.img \
    sdm845-v2.1-mtp-overlay-17107.dtbo sdm845-v2.1-mtp-overlay-17127.dtbo

# Image.gz-dtb + 原厂 ramdisk + 官方 cmdline -> boot 镜像
python tools/ci_assemble.py boot boot.img Image.gz-dtb stock_boot.img cmdline.txt

fastboot flash dtbo dtbo.img
fastboot flash boot boot.img
fastboot reboot
```

## 已知坑（血泪版）

1. **cpio 布局不能重建**：ramdisk 里新增/删除任何条目都可能导致 bootloader 后立即挂死。唯一稳定做法是保留原厂条目、把 `init` 改名 `realinit`、在最前面插入新的 `init`。
2. **这台内核没有 devtmpfs**，`/dev/block/*` 节点必须在 init 里自己 `mknod`；而且 UFS 是**动态主设备号 259**，不能写死 8。
3. **`mknod` 模式位**：字符设备用 `020600`，块设备用 `060600`（写成 060600 建字符设备会得到 ENOENT）。
4. **`/dev/kmsg` 打不开**（无 devtmpfs）→ 改 `mount proc` + 读 `/proc/kmsg`，或直接把日志写裸分区 `/dev/frp`(8:5)。
5. **panic 会吞掉块设备脏页** → 每写一条日志都要 `fsync`。
6. **dtbo 分区放的是 overlay**，base dtb 追加在内核尾部（`Image.gz-dtb`）；把 base dtb 当 overlay 塞进 dtbo 必死。
7. **失败后自动进 fastboot**：往 `/dev/misc` 写 32 字节 BCB `bootonce-bootloader`，比手动按键可靠。
8. `fastboot fetch logdump` 在这台 ABL 上不支持，拿不到任何分区内容。
9. OPPO ABL 在某次 boot 失败后会自动回落到 `bootbak`（上一次能启动的内核）。

## 状态

见 [docs/STATUS.md](docs/STATUS.md)。
