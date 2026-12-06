# v0.1 — CI 内核构建产物

来源：GitHub Actions `build-kernel`  
源码：`findx-dev/android_kernel_oppo_sdm845` @ `lineage-22.2`  
配置：`vendor/sdm845-perf_defconfig` + `vendor/oplus/sdm845-common.config` + `vendor/oplus/findx.config`

```
Linux version 4.9.337-perf-g4354485fe279 (runner@runnervm986ps) gcc 11.4.0
```

## 文件

| 文件 | 大小 | 说明 |
|---|---|---|
| `Image.gz-dtb` | 13,970,647 | 内核，尾部追加 `sdm845-v2.1-17107` / `-17127` 两份 base dtb |
| `sdm845-v2.1-mtp-overlay-17107.dtbo` | 200,242 | dtbo 分区 entry 0（base = `sdm845-v2.1-17107.dtb`） |
| `sdm845-v2.1-mtp-overlay-17127.dtbo` | 200,027 | dtbo 分区 entry 1（base = `sdm845-v2.1-17127.dtb`） |
| `dtbo-dev.img` | 405,504 | 上面两个 overlay 组成的 dtbo 分区镜像（page 对齐，entry id 0/1） |

> 另有一个调试用 boot 镜像 `boot-dev-log.img`（64 MB，`Image.gz-dtb` + 原厂 ramdisk + logger），超出网页上传限制，未上传。需要时本地重建：
>
> ```bash
> python tools/ci_assemble.py boot boot-dev-log.img Image.gz-dtb stock_boot.img cmdline.txt
> ```

## 自测结果（PAFM00 / SDM845 v2.1 / A-only / 已解锁）

刷入 `dtbo-dev.img` + 调试 boot（同一 `Image.gz-dtb`）：

- **9–12 秒后自动回到 fastboot**，全程无画面、无 adb；
- `/dev/frp`(8:5) 中没有 logger 写入的内容 → **内核未进入用户态**，在极早期失败；
- 已排除：dtbo 布局（原厂连续布局也试过）、cmdline（用官方 `BOARD_KERNEL_CMDLINE`）、overlay 缺失。

结论：**这一版内核目前无法在 PAFM00 上启动**，仅作可复现构建产物存档。

## 校验

```
sha256sum -c SHA256SUMS.txt
```
