# How to install HackiOS GSI

## What you need

- A phone with an unlocked bootloader and dynamic partitions
- An Android 12 vendor or newer
- arm64, ARMv8.2 (Cortex-A55/A75) or newer
- Linux 4.19 or newer; 5.13 or newer if the processor has pointer authentication. 4.19 was tried on a
  Xiaomi Mi 10T: [the steps for it](../../README.md#install-on-a-xiaomi-mi-10t)
- 27 GB of free space
- Wi-Fi: the phone downloads iOS (10.4 GB) from Apple
- Your phone's stock firmware, in case something goes wrong

Unlocking the bootloader erases the phone. Back up first.

## Download

For phones with Linux 4.19: `HackiOS-GSI-4.19-v4-arm64.img.xz`, 780 MB, from
[Releases](https://github.com/Novicek000/hakios-gsi-linuxlvl4/releases). SHA-256:

```
88e31660fc6be02225df3f5839e85b487f88b58b9bc3e4934dd6a1485ad18917
```

For other phones, the first image, without the 4.19 patches:
[HackiOS-GSI-iOS27.2-arm64.img.xz](https://drive.google.com/file/d/1FKeFIig5hh92RVkNp7Mi3KDN7nO36Bj5/view), 1 GB.

SHA-256:

```
1e0526052f11eb77bb7e532b631625b4518a0ae8a1a997cbc290d659fa3ee5b5
```

## Install with DSU Sideloader

The image goes in through Android's DSU (Dynamic System Updates). Your own system is not replaced.

1. Install [DSU Sideloader](https://github.com/VegaBobo/DSU-Sideloader/releases/latest).
2. Put the `.img.xz` file on the phone. Do not unpack it.
3. Open DSU Sideloader, pick a working folder, then select the file.
4. Set the userdata size to 24 GB or more and tap Install.
   Without root or Shizuku the app shows an `adb` command: run it from a computer.
5. When it is ready, tap Restart in the notification.

**Do not flash this image with fastboot.**

## First start

1. The phone starts into HackiOS. Tap "Choose a Wi-Fi Network", choose one and type its password.
2. It downloads iOS from Apple. Keep it on the charger. If it is turned off or loses the network, it goes on where it was.
3. iOS starts when the bar is full. The first start takes some minutes.

Without Wi-Fi, give it the IPSW from a computer instead (its address is in
[`SETUP/build.config.gsi`](../../SETUP/build.config.gsi)), then tap "Try Again" or restart:

```sh
adb push iPhone12,1_27.2_24B119_Restore.ipsw /data/darwin/ios/restore.ipsw
```

## Back to Android

Reboot: the next start is your own system. To remove HackiOS and its data, tap Discard in the DSU notification.

## Safety

On a phone whose keymaster is Qualcomm's older one (a Mi 10T, for example), HackiOS's data is not encrypted. The kernel's log
says so: `darwin-fstab: ... the GSI's /data is NOT encrypted`.

`adb` is open in this image: root over USB, with no key asked for. Anyone with the phone and a cable can read everything in
HackiOS. Do not put your accounts or important passwords in it.

There are no calls, SMS or mobile data, so **no emergency calls**. No App Store and no Apple ID.

## If it does not work

Say what phone it is and send the log:

```sh
adb pull /data/local/tmp/darwin/install.log
```

If HackiOS does not start at all, go back to your own system: hold the power button until the phone restarts. Do not start
HackiOS again and do not discard it before you have the logs. With root (Magisk), and `adb` on in the developer options:

```sh
gsi/install.sh logs
```

or by hand:

```sh
adb shell su -c "'cp -r /metadata/darwin /data/local/tmp/hackios-logs && chmod -R a+rX /data/local/tmp/hackios-logs'"
adb pull /data/local/tmp/hackios-logs
```

The logs have the names of the Wi-Fi networks around you. Remove them before you post them.
