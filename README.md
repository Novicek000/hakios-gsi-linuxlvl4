# HackiOS GSI

iOS as an Android GSI: a system image that runs iOS's user space on XNU, which runs as a program on the Linux an arm64
Android phone already has. This branch holds what builds that image, with the patches that make it start on phones with
**Android kernel 4.19**, and no kernel sources.

There are no Apple files here: no firmware, no IPSW, no system image, no screenshot. You make them on your own machine
from files you have, or the phone downloads iOS from Apple itself.

## Tested on

| | |
| --- | --- |
| Phone | Xiaomi Mi 10T (`apollo`), Snapdragon 865, Adreno 650 |
| Linux | 4.19.325 |
| System | A custom ROM of Android 17, rooted with Magisk, with TWRP |
| Image | Built from this branch ([how](doc/gsi/build-4.19.md)), installed with DSU Sideloader |

**iOS starts on it.** The installer, touch, Wi-Fi, the download of iOS and `adb` work too. Not confirmed yet: the GPU, sound,
Bluetooth and the camera. Other phones with Linux 4.19 have not been tried.

## What the 4.19 patches do

- **`/dev/ion`:** the image gives it its SELinux label and access rules. Android 17's GSI leaves them to the phone's own
  `system_ext`; without them Qualcomm's keymaster and gatekeeper do not start.
- **`/data`:** Google's `vold` cannot ask Qualcomm's older keymaster for a hardware-wrapped key. On such a phone, and only
  while the image runs through DSU, HackiOS's own `/data` is made without encryption. Your ROM's data is not touched.
- **Logs:** the beginning of the boot log, Android's log and the installer's log are kept in `/metadata/darwin`, to be read
  from your own system after a start that failed.
- **`adb`** works even when `/data` could not be mounted.

[doc/gsi/gsi-internals.md](doc/gsi/gsi-internals.md) has the details.

> [!WARNING]
> In this version HackiOS's data is **not encrypted** on phones like the Mi 10T, and `adb` gives root to anyone with a
> cable. Do not put your accounts or important passwords in it. There are no calls, SMS or mobile data, so
> **no emergency calls**.

## Install on a Xiaomi Mi 10T

Before you start:

1. Unlock the bootloader. This erases the phone: back up first.
2. Install TWRP for `apollo`.
3. Install a ROM of Android 17. Recommended:
   [Evolution X for the Mi 10T / Mi 10T Pro](https://xdaforums.com/t/rom-unofficial-17-apollo-apollopro-evolution-x-xiaomi-mi-10t-mi-10t-pro.4796920/).
4. Install Magisk.

Then install HackiOS:

5. [Build the image](doc/gsi/build-4.19.md) on a computer; there is no finished one to download. Copy
   `HackiOS-GSI-4.19-arm64.img.xz` to the phone. Do not unpack it there.
6. Install [DSU Sideloader](https://github.com/VegaBobo/DSU-Sideloader/releases/latest) and give it root.
7. Pick a working folder, select the image, set the userdata size to 24 GB or more and tap Install. You need 27 GB of free
   space.
8. Tap Restart in the notification.
9. Choose a Wi-Fi network. The phone downloads iOS (10.4 GB) from Apple; keep it on the charger. iOS starts when the bar
   is full, and the first start takes some minutes.

**Do not flash the image with fastboot or TWRP.** To go back to Android, reboot. To remove HackiOS and its data, tap
Discard in the DSU notification.

If it stays at the Mi logo for more than 5 minutes, hold the power button until the phone restarts into your ROM, and
[collect the logs](doc/gsi/install.md#if-it-does-not-work) before you start HackiOS again.

Other phones: [doc/gsi/install.md](doc/gsi/install.md).

## Build

**The image for Linux 4.19, step by step: [doc/gsi/build-4.19.md](doc/gsi/build-4.19.md).** This branch does not build the kernel, the
GPU's host or iOS's side for it: they are taken from the published HackiOS image.

In general, with everything built by yourself:

```sh
makedefs/toolchain.sh                      # the cross compiler for iOS's side, once
export GSI_BASE=system.img                 # Google's Android GSI for arm64
export GSI_KERNEL=kernel.gsi               # the kernel, built beforehand (see below)
gsi/build.sh check                         # what is still missing
gsi/build.sh
```

`GSI_IOS=phone` makes an image without iOS in it. [doc/gsi/gsi.md](doc/gsi/gsi.md) says what each layer needs,
[doc/gsi/setup.md](doc/gsi/setup.md) how an image without iOS sets itself up.

## The kernel

`kernel.gsi` is XNU built as a Linux program. This branch does not build it: its sources, with the rest of the tree, are
in `HackiOS-GSI-source.tar.xz`, beside the published image: [download](https://drive.google.com/drive/folders/1-q9GpXftPkqYz6uBRm-Do4sS6KbxH7Xz).

## What is here

| Directory | What |
| --- | --- |
| [`gsi/`](gsi/README.md) | The image: its layers, what runs on Android, the GPU, the installer |
| `userland/` | What is put into iOS, and the programs beside it |
| `makedefs/` | The cross compiler |
| `SETUP/` | The build's configurations |
| `tools/` | Images, APFS, phones' descriptions |
| `tests/` | Tests that need no phone: `tests/run.sh` |

## Licence

`userland/`, `gsi/kernel/`, `gsi/drivers/` and `makedefs/deps/` are under the Apple Public Source License 2.0
([APPLE_LICENSE](APPLE_LICENSE)). The rest of our work is MIT ([LICENSE](LICENSE)). [NOTICE.md](NOTICE.md) says which file
has which, and what is others'.
