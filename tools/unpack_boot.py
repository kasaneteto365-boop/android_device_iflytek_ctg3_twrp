#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unpack the stock Android boot.img into a TWRP build input.

This tree does not ship a kernel or a DTB: they are device specific and
cannot be extracted from a non-rooted running system. Point this script at
the official boot.img (OTA payload, vendor update package or
`fastboot fetch boot`) and it writes what the build needs:

    prebuilt/Image           stock kernel
    prebuilt/dtb/*.dtb       stock DTB (boot header v2)
    prebuilt/bootargs.mk     addresses, page size, cmdline, header version

It understands boot image header v0..v4. For header v3/v4 the DTB lives in
vendor_boot.img and is read from a second file passed with --vendor-boot.
"""

import argparse
import os
import struct
import sys

PAGE_CANDIDATES = (2048, 4096, 8192, 16384)


def u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def u64(data, off):
    return struct.unpack_from("<Q", data, off)[0]


def round_up(n, page):
    return (n + page - 1) // page * page


def parse_header(data):
    if len(data) < 44 or data[:8] != b"ANDROID!":
        raise SystemExit("not an Android boot image (bad ANDROID! magic)")

    version = u32(data, 40)
    if version not in (0, 1, 2, 3, 4):
        # Very old images have a zero word at offset 40 ("unused").
        version = 0

    hdr = {"header_version": version}
    if version in (0, 1, 2):
        hdr.update(
            kernel_size=u32(data, 8),
            kernel_addr=u32(data, 12),
            ramdisk_size=u32(data, 16),
            ramdisk_addr=u32(data, 20),
            second_size=u32(data, 24),
            second_addr=u32(data, 28),
            tags_addr=u32(data, 32),
            page_size=u32(data, 36),
            os_version=u32(data, 44),
            name=data[48:64].split(b"\0")[0].decode("ascii", "replace"),
            cmdline=data[64:64 + 512].split(b"\0")[0].decode("ascii", "replace"),
            extra_cmdline=data[608:608 + 1024].split(b"\0")[0].decode("ascii", "replace"),
        )
        if version == 1:
            hdr["recovery_dtbo_size"] = u32(data, 1632)
            hdr["recovery_dtbo_offset"] = u64(data, 1636)
            hdr["header_size"] = u32(data, 1644)
        if version == 2:
            hdr["recovery_dtbo_size"] = u32(data, 1632)
            hdr["recovery_dtbo_offset"] = u64(data, 1636)
            hdr["header_size"] = u32(data, 1644)
            hdr["dtb_size"] = u32(data, 1648)
            hdr["dtb_addr"] = u64(data, 1652)
    else:
        header_size = u32(data, 20)
        if header_size not in (1580, 1584):
            raise SystemExit("unexpected v%d header size %d" % (version, header_size))
        cmdline_len = 1536
        hdr.update(
            kernel_size=u32(data, 8),
            ramdisk_size=u32(data, 12),
            os_version=u32(data, 16),
            header_size=header_size,
            cmdline=data[44:44 + cmdline_len].split(b"\0")[0].decode("ascii", "replace"),
        )
        if version == 4:
            hdr["signature_size"] = u32(data, 1580)
    return hdr


def layout(hdr):
    """Return (kernel_off, ramdisk_off, second_off, recovery_dtbo_off, dtb_off)."""
    page = hdr.get("page_size") or 4096
    if hdr["header_version"] in (3, 4):
        kernel_off = page
        ramdisk_off = kernel_off + round_up(hdr["kernel_size"], page)
        return kernel_off, ramdisk_off, None, None, None

    kernel_off = page
    ramdisk_off = kernel_off + round_up(hdr["kernel_size"], page)
    second_off = ramdisk_off + round_up(hdr["ramdisk_size"], page)
    dtbo_off = second_off + round_up(hdr.get("second_size", 0), page)
    dtb_off = dtbo_off + round_up(hdr.get("recovery_dtbo_size", 0), page)
    return kernel_off, ramdisk_off, second_off, dtbo_off, dtb_off


def split_fdt(blob):
    """Split a concatenated FDT table (RK boot images may append several)."""
    blobs = []
    off = 0
    while off + 8 <= len(blob):
        if blob[off:off + 4] != b"\xd0\x0d\xfe\xed":
            break
        size = int.from_bytes(blob[off + 4:off + 8], "big")
        if size <= 0 or off + size > len(blob):
            break
        blobs.append(blob[off:off + size])
        off += size
    return blobs


def parse_vendor_header(data):
    """Parse the Android vendor_boot header (v3/v4)."""
    if len(data) < 2112 or data[:8] != b"ANDROID!":
        raise SystemExit("not a vendor_boot image (bad ANDROID! magic)")
    version = u32(data, 8)
    if version not in (3, 4):
        raise SystemExit("vendor_boot has header v%d, expected 3 or 4" % version)
    hdr = {
        "header_version": version,
        "page_size": u32(data, 12) or 4096,
        "vendor_ramdisk_size": u32(data, 24),
        "dtb_size": u32(data, 2100),
    }
    if version == 4:
        hdr["bootconfig_size"] = u32(data, 2112) if len(data) >= 2116 else 0
    return hdr


def fmt_hex(value):
    return "0x%08x" % value


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("boot_img", help="stock boot.img")
    ap.add_argument("--vendor-boot", help="stock vendor_boot.img (header v3/v4 only)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  "..", "prebuilt"),
                    help="output directory, default ../prebuilt")
    ap.add_argument("--name", default="rk3588-ctg3", help="DTB file name (without .dtb)")
    ap.add_argument("--dump-ramdisk", action="store_true",
                    help="also write the stock ramdisk for reference")
    ap.add_argument("--all-dtbs", action="store_true",
                    help="write every FDT in the DTB area (default: first only, "
                         "which is what the device boots with dtb_idx=0)")
    args = ap.parse_args()

    with open(args.boot_img, "rb") as f:
        data = f.read()

    hdr = parse_header(data)
    page = hdr.get("page_size") or 4096
    kernel_off, ramdisk_off, second_off, dtbo_off, dtb_off = layout(hdr)
    version = hdr["header_version"]

    print("boot.img: %s" % args.boot_img)
    print("  header version : %d" % version)
    print("  page size      : %d" % page)
    print("  kernel         : %d bytes @ 0x%x" % (hdr["kernel_size"], kernel_off))
    print("  ramdisk        : %d bytes @ 0x%x" % (hdr["ramdisk_size"], ramdisk_off))
    if version <= 2:
        print("  second         : %d bytes" % hdr.get("second_size", 0))
        print("  kernel addr    : %s" % fmt_hex(hdr["kernel_addr"]))
        print("  ramdisk addr   : %s" % fmt_hex(hdr["ramdisk_addr"]))
        print("  second addr    : %s" % fmt_hex(hdr["second_addr"]))
        print("  tags addr      : %s" % fmt_hex(hdr["tags_addr"]))
        print("  dtb            : %d bytes" % hdr.get("dtb_size", 0))
        if hdr.get("dtb_size"):
            print("  dtb addr       : 0x%016x" % hdr["dtb_addr"])
        cmdline = (hdr["cmdline"] + " " + hdr["extra_cmdline"]).strip()
    else:
        cmdline = hdr["cmdline"].strip()
    print("  cmdline        : %s" % cmdline)

    out = os.path.abspath(args.out)
    dtb_dir = os.path.join(out, "dtb")
    os.makedirs(dtb_dir, exist_ok=True)

    kernel = data[kernel_off:kernel_off + hdr["kernel_size"]]
    if not kernel:
        raise SystemExit("empty kernel in boot image")
    with open(os.path.join(out, "Image"), "wb") as f:
        f.write(kernel)
    print("wrote %s (%d bytes)" % (os.path.join(out, "Image"), len(kernel)))

    dtb = b""
    if version == 2 and hdr.get("dtb_size"):
        dtb = data[dtb_off:dtb_off + hdr["dtb_size"]]
    elif args.vendor_boot:
        with open(args.vendor_boot, "rb") as f:
            vdata = f.read()
        vhdr = parse_vendor_header(vdata)
        # vendor_boot v3/v4: header(page), vendor_ramdisk, [bootconfig], DTB.
        vpage = vhdr["page_size"] or page
        voff = vpage + round_up(vhdr["vendor_ramdisk_size"], vpage)
        if vhdr["header_version"] == 4:
            voff += round_up(vhdr.get("bootconfig_size", 0), vpage)
        dtb_size = vhdr["dtb_size"]
        dtb = vdata[voff:voff + dtb_size]
        if not dtb and len(vdata) > voff:
            dtb = vdata[voff:]
    if dtb:
        if dtb[:4] != b"\xd0\x0d\xfe\xed":
            print("WARNING: DTB does not start with the FDT magic", file=sys.stderr)
        blobs = split_fdt(dtb)
        if not blobs:
            blobs = [dtb]
        elif len(blobs) > 1 and not args.all_dtbs:
            print("note: DTB area holds %d concatenated FDTs (%d bytes); writing "
                  "only the first one (pass --all-dtbs for all)"
                  % (len(blobs), len(dtb)))
            blobs = blobs[:1]
        for i, blob in enumerate(blobs):
            name = args.name + ("" if i == 0 else ".%d" % i) + ".dtb"
            dtb_path = os.path.join(dtb_dir, name)
            with open(dtb_path, "wb") as f:
                f.write(blob)
            print("wrote %s (%d bytes)" % (dtb_path, len(blob)))
    elif version == 2:
        print("WARNING: header v2 but no DTB found; pass --vendor-boot", file=sys.stderr)
    else:
        print("WARNING: no DTB (header v%d); pass --vendor-boot with the stock "
              "vendor_boot.img" % version, file=sys.stderr)

    if args.dump_ramdisk:
        rd = data[ramdisk_off:ramdisk_off + hdr["ramdisk_size"]]
        rd_path = os.path.join(out, "stock-ramdisk.img")
        with open(rd_path, "wb") as f:
            f.write(rd)
        print("wrote %s (%d bytes)" % (rd_path, len(rd)))

    args_lines = ["# Generated by tools/unpack_boot.py from %s -- do not edit."
                  % os.path.basename(args.boot_img), ""]
    args_lines.append("BOARD_BOOT_HEADER_VERSION := %d" % version)
    args_lines.append("BOARD_MKBOOTIMG_ARGS += --header_version %d" % version)
    if version <= 2:
        # base 0 keeps the stock absolute load addresses untouched:
        # mkbootimg writes base + offset into the header.
        args_lines.append("BOARD_KERNEL_PAGESIZE := %d" % page)
        args_lines.append("BOARD_KERNEL_BASE := 0x00000000")
        args_lines.append("BOARD_KERNEL_OFFSET := %s" % fmt_hex(hdr["kernel_addr"]))
        args_lines.append("BOARD_RAMDISK_OFFSET := %s" % fmt_hex(hdr["ramdisk_addr"]))
        args_lines.append("BOARD_SECOND_OFFSET := %s" % fmt_hex(hdr["second_addr"]))
        args_lines.append("BOARD_TAGS_OFFSET := %s" % fmt_hex(hdr["tags_addr"]))
        if version == 2 and hdr.get("dtb_size"):
            args_lines.append("BOARD_DTB_OFFSET := 0x%016x" % hdr["dtb_addr"])
        # The build only forwards --base/--pagesize/--cmdline/--dtb; every
        # load offset has to go through BOARD_MKBOOTIMG_ARGS.
        args_lines.append(
            "BOARD_MKBOOTIMG_ARGS += --kernel_offset %s --ramdisk_offset %s"
            " --second_offset %s --tags_offset %s"
            % (fmt_hex(hdr["kernel_addr"]), fmt_hex(hdr["ramdisk_addr"]),
               fmt_hex(hdr["second_addr"]), fmt_hex(hdr["tags_addr"])))
        if version == 2 and hdr.get("dtb_size"):
            args_lines.append("BOARD_MKBOOTIMG_ARGS += --dtb_offset 0x%016x"
                              % hdr["dtb_addr"])
    else:
        args_lines.append("BOARD_KERNEL_PAGESIZE := %d" % page)
    args_lines.append("BOARD_KERNEL_CMDLINE := %s" % cmdline)
    args_lines.append("")

    bootargs = os.path.join(out, "bootargs.mk")
    with open(bootargs, "w") as f:
        f.write("\n".join(args_lines))
    print("wrote %s" % bootargs)
    print("\nNext: make sure prebuilt/Image, prebuilt/dtb/*.dtb and "
          "prebuilt/bootargs.mk exist, then build.")


if __name__ == "__main__":
    main()
