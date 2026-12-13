# TWRP device tree for the iFLYTEK ctg3 (RK3588)

[![Build TWRP recovery](https://github.com/kasaneteto365-boop/android_device_iflytek_ctg3_twrp/actions/workflows/build-twrp.yml/badge.svg)](https://github.com/kasaneteto365-boop/android_device_iflytek_ctg3_twrp/actions/workflows/build-twrp.yml)

TWRP 12.1 (Android 12.1) device tree for the **iFLYTEK ctg3**, a 10.5-inch
study tablet built on the Rockchip **RK3588**.

| Item | Value |
| --- | --- |
| SoC | Rockchip RK3588 (4x Cortex-A76 + 4x Cortex-A55) |
| Display | 2560x1600 panel, scanout landscape, Android UI portrait (rotation 270) |
| Touch | Goodix touchscreen + stylus, raw axes X 0…1600, Y 0…2560 |
| Storage | NVMe SSD (`/dev/block/nvme0n1`), GPT, 15 partitions |
| RAM | 8 GB |
| OS | Android 12 (SDK 32), kernel 5.10.66 aarch64 |
| Boot | U-Boot + Android 12 dynamic partitions (`super`), **no A/B** |
| Encryption | none (`ro.crypto.state=unsupported`) |

## Status

- Device tree: complete.
- Recovery: TWRP **3.7.1_12-0** built and **verified on the device**
  (2026-09-28 build). The verified image is attached to the
  [Releases](../../releases) page; extracted directly from the recovery
  partition of a running unit, so it is byte-for-byte what the bootloader
  actually boots.
- The mount table (`recovery.fstab`) and init script in this tree are the
  exact files from that verified image, so a rebuild from this tree should
  reproduce the same recovery.

Verified image checksum: `b47aef2eb274976bd56a495e31807d86b31865b1055deb0fdab2208ff6289afc`
(`twrp-ctg3-3.7.1_12-0.img`, 100663296 bytes, in Releases).

> The verified image is packaged as a Rockchip **`RKMARK`** container
> (96 MiB), not as a plain AOSP `recovery.img`. Flashing it with `dd` to the
> `recovery` partition works. A plain `mka recoveryimage` output is a
> standard Android boot image; whether this bootloader accepts that format
> has **not** been verified on hardware. If it does not, use the image from
> Releases or wrap the build output with your vendor packaging step.

## Quick start

```bash
mkdir -p twrp && cd twrp

repo init -u https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp \
          -b twrp-12.1 --depth=1
repo sync -j"$(nproc)" --force-sync --no-clone-bundle --no-tags

git clone https://github.com/kasaneteto365-boop/android_device_iflytek_ctg3_twrp \
          device/iflytek/ctg3
cd device/iflytek/ctg3
```

The kernel (`prebuilt/Image`), the DTB (`prebuilt/dtb/*.dtb`) and the
mkbootimg arguments (`prebuilt/bootargs.mk`) are distributed as release
assets because of their size:

```bash
gh release download --repo kasaneteto365-boop/android_device_iflytek_ctg3_twrp \
    --pattern 'Image' --pattern 'rk3588-ctg3.dtb' --pattern 'bootargs.mk'
mkdir -p prebuilt/dtb
mv Image prebuilt/Image
mv rk3588-ctg3.dtb prebuilt/dtb/
mv bootargs.mk prebuilt/
```

If you prefer to extract them yourself from the stock firmware, use the
bundled tool (see [Extracting the kernel and DTB](#extracting-the-kernel-and-dtb)).

Build:

```bash
cd ../../..
source build/envsetup.sh
export ALLOW_MISSING_DEPENDENCIES=true
lunch twrp_ctg3-eng
mka recoveryimage -j"$(nproc)"
```

Output: `out/target/product/ctg3/recovery.img`.

The GitHub Actions workflow `.github/workflows/build-twrp.yml` does the same
on `ubuntu-22.04` and uploads the image as an artifact.

## Flashing

The verified way is a raw write from a rooted Android shell:

```bash
# on the device, as root
dd if=twrp-ctg3-3.7.1_12-0.img of=/dev/block/by-name/recovery bs=1M
sync
reboot recovery
```

Make a backup of the current recovery partition first:

```bash
dd if=/dev/block/by-name/recovery of=/sdcard/recovery-backup.img bs=1M
```

`fastboot flash recovery <image>` may work if the bootloader is unlocked,
but it was not the path used for the verified image.

## Partition layout

GPT partitions of `/dev/block/nvme0n1` (all also exposed as
`/dev/block/by-name/<name>` by ueventd):

| # | Name | Size | Contents |
| --- | --- | --- | --- |
| p1 | `security` | 4 MiB | vendor security blob |
| p2 | `uboot` | 6 MiB | U-Boot (FIT image) |
| p3 | `trust` | 4 MiB | ARM Trusted Firmware |
| p4 | `misc` | 4 MiB | Android bootloader control block |
| p5 | `dtbo` | 4 MiB | device tree overlays |
| p6 | `vbmeta` | 1 MiB | AVB metadata (disabled) |
| p7 | `boot` | 48 MiB | kernel + ramdisk + DTB |
| p8 | `recovery` | 96 MiB | TWRP |
| p9 | `backup` | 384 MiB | vendor backup slot |
| p10 | `cache` | 10 GiB | cache |
| p11 | `metadata` | 16 MiB | encryption metadata (unused) |
| p12 | `baseparameter` | 1 MiB | Rockchip display parameters |
| p13 | `private_hwc` | 50 MiB | vendor hardware composer data |
| p14 | `super` | 10 GiB | dynamic partitions (system, system_ext, vendor, vendor_dlkm, product, odm, odm_dlkm) |
| p15 | `userdata` | rest (~456 GiB) | f2fs user data |

## Extracting the kernel and DTB

```bash
python3 tools/unpack_boot.py /path/to/stock-boot.img
```

Writes `prebuilt/Image`, `prebuilt/dtb/rk3588-ctg3.dtb` (first FDT; the stock
DTB area holds two concatenated FDTs and the device boots with `dtb_idx=0`)
and `prebuilt/bootargs.mk` with the page size, load addresses and cmdline.
Pass `--all-dtbs` to write every FDT.

You need the stock `boot.img`. On the running tablet it can be dumped from a
root shell:

```bash
dd if=/dev/block/by-name/boot of=/sdcard/boot.img bs=1M
```

## What is configured, and why

- **Dynamic partitions**: `BOARD_USES_METADATA_PARTITION := true`, 10 GiB
  `super`; the fstab lists `system`, `system_ext`, `vendor`, `vendor_dlkm`,
  `product`, `odm`, `odm_dlkm` as `logical` and TWRP maps them from `super`
  at boot.
- **fstab format**: `<mount point> <fs> <block device> flags=<...>` (v1
  layout, semicolon-separated TWRP flags). This is exactly the file from the
  verified image.
- **`/mnt/vendor`**: the vendor `private_hwc` partition is mounted there; the
  init script creates the parent directory.
- **Backlight**: `/sys/class/backlight/backlight`, max brightness 255
  (verified on the device).
- **CPU temperature**: `/sys/class/thermal/thermal_zone0/temp` (type
  `soc-thermal`).
- **USB OTG**: the Type-C port is `fc000000.usb`; the init script sets the
  configfs gadget properties so TWRP can mount USB mass storage through the
  port.
- **No crypto**: the stock firmware reports `ro.crypto.state=unsupported`,
  so `TW_INCLUDE_CRYPTO` is not set.
- **No AVB re-signing**: `BOARD_AVB_ENABLE := false`; the tree only builds
  images. `verifiedbootstate=orange` on the device (unlocked) accepts them.
- **`/dev/block/by-name/*`**: created by Android's ueventd from the kernel
  partition names, not by a hand-written ueventd.rc.

## Repository layout

```
BoardConfig.mk                     board configuration and TWRP flags
device.mk                          product definition
twrp_ctg3.mk                       lunch target
AndroidProducts.mk                 product makefile list
recovery.fstab                     TWRP mount table (verified)
recovery/root/init.recovery.rk30board.rc  recovery init (verified)
prebuilt/                          kernel, DTB, mkbootimg args (release assets)
tools/unpack_boot.py               stock boot.img -> prebuilt/*
tools/make_blank_vbmeta.sh         helper to wipe vbmeta if needed
.github/workflows/build-twrp.yml   CI build
```

## Notes and limits

- The device has **no A/B slots**; recovery lives in its own partition.
- SELinux runs in permissive mode on the stock `userdebug` firmware; this tree
  does not change policy.
- Only the recovery image is built here; no system/vendor images.
- The serial number is deliberately not embedded in any file in this tree.

## License

Apache License 2.0, see [LICENSE](LICENSE). The TWRP recovery itself is
distributed under its own licenses (GPL-2.0 for the kernel, Apache-2.0 for
TWRP).
