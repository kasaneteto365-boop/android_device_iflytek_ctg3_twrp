# SPDX-License-Identifier: Apache-2.0

CTG3_PATH := device/iflytek/ctg3

$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/base.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/languages_full.mk)

$(call inherit-product, vendor/twrp/config/common.mk)

PRODUCT_SHIPPING_API_LEVEL := 31

# Install the recovery init script into the recovery ramdisk root. The copy to
# $(TARGET_COPY_OUT_RECOVERY)/root is the direct route; the copy to root/ is
# what AOSP's recovery image rule (build/make/core/Makefile) forwards from the
# first-stage ramdisk. One of the two always lands.
PRODUCT_COPY_FILES += \
    $(CTG3_PATH)/recovery/root/init.recovery.rk30board.rc:root/init.recovery.rk30board.rc \
    $(CTG3_PATH)/recovery/root/init.recovery.rk30board.rc:$(TARGET_COPY_OUT_RECOVERY)/root/init.recovery.rk30board.rc

