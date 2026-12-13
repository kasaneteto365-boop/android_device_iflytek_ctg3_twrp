# Changelog

## v1.0.0 — 2026-12-13

Initial public release of the TWRP device tree for the iFLYTEK ctg3 (RK3588).

- Board configuration for RK3588 / rk30board, boot header v2, kernel + DTB +
  cmdline extracted from the stock boot image.
- TWRP 12.1 tree; recovery 3.7.1_12-0 built and verified on hardware.
- `recovery.fstab` and `init.recovery.rk30board.rc` are the exact files from
  the verified image (v1 mount table, 270-degree UI rotation, USB configfs
  gadget, `/mnt/vendor` pre-created).
- `tools/unpack_boot.py` splits the concatenated stock DTB area (first FDT by
  default, `--all-dtbs` for all).
- GitHub Actions workflow builds `recovery.img` and uploads it as an artifact.
- Kernel, DTB and mkbootimg arguments are distributed as release assets.
