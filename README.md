# TWRP device tree for the iFLYTEK ctg3 (RK3588 / Android 12)

This is a minimal, buildable [TWRP](https://twrp.me) device tree for the
iFLYTEK **ctg3** tablet (Rockchip RK3588, Android 12). It is not a full
AOSP tree: it is the `device/iflytek/ctg3` folder that is dropped into the
TWRP 12.1 minimal manifest.

Everything under `BoardConfig.mk`, `recovery.fstab` and `tools/` was
derived from the running device (`getprop`, `dumpsys`, `/proc/mounts`,
`/proc/partitions` and `/dev/block/by-name`) and from the TWRP 12.1
sources. The kernel and the DTB are **not** included — see
[Kernel and DTB](#kernel-and-dtb).

### 中文速览

- 本仓库只有 `device/iflytek/ctg3` 这一个设备树目录，不含内核；内核与
  DTB 需要用本机官方 `boot.img` 生成：`python3 tools/unpack_boot.py stock-boot.img`。
- TWRP 源码用 12.1 最小清单：`repo init -u
  https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp -b twrp-12.1`，
  然后把本目录放到 `device/iflytek/ctg3`，`lunch twrp_ctg3-eng && mka recoveryimage`。
- 目前尚未在真机上启动验证；首次测试前请先备份原厂 `recovery`/`boot`，
  详见 [Flash and rollback](#flash-and-rollback)。

## Device facts

| item | value |
| --- | --- |
| product / device | `ctg3` |
| brand / manufacturer | iFLYTEK |
| SoC | Rockchip RK3588 (`ro.board.platform=rk3588`, `ro.hardware=rk30board`) |
| kernel | 5.10.66, arm64, 4 KiB pages, non-GKI |
| Android | 12 (SDK 32), build `SQ3A.220605.009.B1`, userdebug |
| display | 2560x1600, 240 dpi, 60 Hz active mode |
| storage | NVMe, ~500 GB userdata, f2fs |
| partitions | dynamic (`super`, 10 GiB), **no A/B**, separate `recovery` |
| encryption | none (`ro.crypto.state=unsupported`) |

### Partition map

| name | block | size |
| --- | --- | --- |
| security | nvme0n1p1 | 4 MiB |
| uboot | nvme0n1p2 | 6 MiB |
| trust | nvme0n1p3 | 4 MiB |
| misc | nvme0n1p4 | 4 MiB |
| dtbo | nvme0n1p5 | 4 MiB |
| vbmeta | nvme0n1p6 | 1 MiB |
| boot | nvme0n1p7 | 48 MiB |
| recovery | nvme0n1p8 | 96 MiB |
| backup | nvme0n1p9 | 384 MiB |
| cache | nvme0n1p10 | 10 GiB |
| metadata | nvme0n1p11 | 16 MiB |
| baseparameter | nvme0n1p12 | 1 MiB |
| private_hwc | nvme0n1p13 | 50 MiB |
| super | nvme0n1p14 | 10 GiB |
| userdata | nvme0n1p15 | remainder |

Sizes are also available at runtime in `/dev/block/by-name/`; `BoardConfig.mk`
uses 48 MiB for `boot` and 96 MiB for `recovery`.

## Repository layout

```
device/iflytek/ctg3/
├── AndroidProducts.mk      lunch product definition
├── BoardConfig.mk          board / TWRP configuration
├── device.mk               inherit core TWRP product
├── twrp_ctg3.mk            product name and identity
├── recovery.fstab          TWRP v2 fstab (super + static partitions)
├── recovery/root/          files copied into the recovery ramdisk
├── prebuilt/               kernel + DTB + bootargs, generated (gitignored)
├── tools/
│   ├── unpack_boot.py      stock boot.img -> prebuilt/
│   └── make_blank_vbmeta.sh
└── .github/workflows/build-twrp.yml
```

## Kernel and DTB

The tablet is not rooted, so the kernel, the DTB and the vendor fstab
cannot be read from the running system. Extract them from the **official
boot image** instead. Any of these sources works:

1. **OTA / update package** — the vendor update zip (`update.img`, `*.bin`
   or an OTA `payload.bin`) contains `boot.img`. Rockchip `update.img`
   files can be opened with `afptool -unpack` or `rkImageMaker`.
2. **`fastboot fetch`** (bootloader must allow it):
   ```sh
   fastboot fetch boot /tmp/stock-boot.img
   ```
3. **Full firmware dump from a service tool** (Rockchip `RKDevTool`).

Then generate the build inputs:

```sh
python3 tools/unpack_boot.py /tmp/stock-boot.img
# -> prebuilt/Image, prebuilt/dtb/rk3588-ctg3.dtb, prebuilt/bootargs.mk
```

The script understands boot header v0–v4 and preserves the stock load
addresses, page size, cmdline and header version. For header v3/v4 the DTB
lives in `vendor_boot.img`; pass it with `--vendor-boot`.

Commit `prebuilt/Image` and the DTB only if the firmware license allows
redistribution (the Linux kernel is GPL-2.0). Otherwise keep them local and
let CI download them from a release or an artifact.

## Build

Host requirements: Ubuntu 22.04, ≥16 GB RAM, ≥150 GB free disk, Python 3.
The TWRP 12.1 minimal manifest builds on Ubuntu 22.04 without a full AOSP
checkout.

```sh
mkdir -p ~/twrp && cd ~/twrp
repo init -u https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp \
          -b twrp-12.1 --depth=1
repo sync -j"$(nproc)" --force-sync --no-clone-bundle --no-tags

# copy (or symlink) this device tree into place
mkdir -p device/iflytek
cp -a /path/to/device/iflytek/ctg3 device/iflytek/

export ALLOW_MISSING_DEPENDENCIES=true
source build/envsetup.sh
lunch twrp_ctg3-eng
mka recoveryimage -j"$(nproc)"
```

Output: `out/target/product/ctg3/recovery.img`.

The prebuilt kernel/DTB and `prebuilt/bootargs.mk` must exist **before**
`lunch`; `BoardConfig.mk` prints a warning when they are missing.

## Flash and rollback

Unlock the bootloader first (this wipes userdata on most Rockchip devices):

```sh
adb reboot bootloader
fastboot flashing unlock        # or: fastboot oem unlock
```

Back up the stock recovery before overwriting it:

```sh
fastboot fetch recovery /tmp/stock-recovery.img
```

Flash TWRP:

```sh
fastboot flash recovery out/target/product/ctg3/recovery.img
fastboot reboot recovery        # or: adb reboot recovery from Android
```

The hardware key combination for recovery is not documented by the vendor;
`adb reboot recovery` and `fastboot reboot recovery` both work when the
bootloader supports them.

Rollback:

```sh
fastboot flash recovery /tmp/stock-recovery.img
```

## AVB / vbmeta

`BOARD_AVB_ENABLE` is `false`: TWRP does not re-sign `vbmeta`. Flashing
only `recovery` normally leaves the verified-boot chain intact. If the
bootloader refuses to boot an unsigned recovery, disable verification
once (developer devices only, this weakens verified boot):

```sh
python3 external/avb/avbtool make_vbmeta_image --flags 3 \
        --padding_size 4096 --output /tmp/vbmeta-disabled.img
fastboot flash vbmeta /tmp/vbmeta-disabled.img
```

`tools/make_blank_vbmeta.sh` wraps this for an AOSP checkout. Keep the
stock `vbmeta` around; it can be restored with
`fastboot flash vbmeta stock-vbmeta.img`.

## How the tree works

- **Boot image header v2** — the stock boot.img has kernel + ramdisk + DTB
  with header v2. `tools/unpack_boot.py` copies the addresses to
  `prebuilt/bootargs.mk`, and `BOARD_INCLUDE_DTB_IN_BOOTIMG` makes the
  build append `prebuilt/dtb/*.dtb` to `recovery.img`.
- **fstab v2** — `recovery.fstab` uses TWRP's v2 syntax
  (`<device> <mount> <fs> <mount flags> <TWRP flags>`). Dynamic partitions
  use bare names plus the `logical` flag; TWRP maps them out of the
  `super` partition with `fs_mgr_update_logical_partition` and links them
  under `/dev/block/bootdevice/by-name/`.
- **by-name links** — `/dev/block/by-name/*` is normally created by TWRP's
  ueventd from the kernel `PARTNAME` (only for "boot devices"). Because the
  stock cmdline cannot be inspected without root, `recovery/root/init.recovery.rk30board.rc`
  also creates the 15 links explicitly as a safety net.
- **No crypto** — the stock firmware is unencrypted; enabling
  `TW_INCLUDE_CRYPTO` would pull keystore2/vold helpers that are useless
  here.

## Known limitations

- Not yet boot-tested on hardware. The two facts that must be checked
  first on a real unit:
  - the backlight path (`/sys/class/backlight/backlight/brightness`,
    `max_brightness`). If the panel stays dark, boot with `adb` available
    and correct `TW_BRIGHTNESS_PATH` / `TW_MAX_BRIGHTNESS`.
  - the touchscreen. On some Rockchip builds the Goodix driver is a vendor
    module; if touch does not work, mount `vendor` and load the module
    (`TW_LOAD_VENDOR_MODULES`).
- No decryption support (not needed, `ro.crypto.state=unsupported`).
- `fastbootd` depends on the bootloader; the stock one may not implement
  the userspace fastboot protocol.
- MTP/adb over USB requires the stock kernel USB gadget to come up; the
  default `init.recovery.usb.rc` handles it.

## Open source checklist

- The tree is Apache-2.0 (`LICENSE`).
- Do **not** commit `getprop`/`dumpsys` captures that contain the serial
  number, WiFi/BT MAC addresses or other unique identifiers.
- Do not commit the vendor boot/recovery images; link to the official
  firmware instead.
- `.github/workflows/build-twrp.yml` builds `recovery.img` on
  `workflow_dispatch` and uploads it as an artifact. See the comments in
  the workflow for the prebuilt-kernel step.

## References

- TWRP minimal manifest:
  <https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp>
- TWRP device tree documentation:
  <https://twrp.me/faq/howtocompiletwrp.html>
- Rockchip boot image format: `boot.img` header v2 (AOSP `mkbootimg`).
