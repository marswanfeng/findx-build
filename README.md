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
## 已知坑

**1. cpio 布局不能重建**

ramdisk 里新增或删除任何条目，都可能导致 bootloader 之后立即挂死。唯一稳定做法是：保留原厂条目一个不动，把 init 改名成 realinit，再在最前面插入新的 init。

**2. 内核没有 devtmpfs**

/dev/block/* 节点必须在 init 里自己 mknod。而且 UFS 是动态主设备号 259，不能写死成 8。

**3. mknod 的模式位别写错**

字符设备是 020600，块设备是 060600。把字符设备写成 060600，open 会返回 ENOENT（看起来像"设备不存在"，其实是类型错了）。

**4. /dev/kmsg 打不开**

没有 devtmpfs 时该节点不可用。改用下面两种方式之一：

    mount proc /proc && cat /proc/kmsg
    dd if=/dev/kmsg of=/dev/block/by-name/frp

**5. panic 会吞掉块设备脏页**

日志写完不 fsync，内核一 panic 就全丢；每条日志之后都要 fsync。

**6. dtbo 分区里放的是 overlay**

base dtb 是追加在内核尾部的（所以产物叫 Image.gz-dtb），dtbo 分区只放 overlay。把 base dtb 塞进 dtbo 分区，等于让 LK 把两张完整表叠加，必死。

**7. 失败后要能自动进 fastboot**

往 /dev/misc 写 32 字节 BCB，内容是 bootonce-bootloader，比手动按音量键可靠得多。

**8. fastboot fetch 不可用**

这台 ABL 不支持 fastboot fetch logdump，拿不到任何分区内容。

**9. ABL 会自动回落到 bootbak**

某次 boot 失败后，OPPO ABL 会启上一次能启动的内核，所以"没刷机却自己变回 ColorOS 11"是正常现象。

见 [docs/STATUS.md](docs/STATUS.md)。
