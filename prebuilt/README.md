# prebuilt/

This directory is populated by `tools/unpack_boot.py` from the **stock**
boot.img of the iFLYTEK ctg3. The generated files are intentionally not
committed upstream, because they are vendor-provided and device specific:

| file | content |
| --- | --- |
| `Image` | stock kernel (`boot.img` header v2, 4 KiB pages) |
| `dtb/rk3588-ctg3.dtb` | stock device tree blob |
| `bootargs.mk` | base address, offsets, page size, cmdline, header version |

Generate them with:

```sh
python3 ../tools/unpack_boot.py /path/to/stock-boot.img
```

You can commit `Image` and the DTB if you want a repository that builds
out of the box, but check the license of the firmware first: the Linux
kernel is GPL-2.0, vendor DTBs usually ship under the same terms, but the
boot image as a whole is not redistributable.

