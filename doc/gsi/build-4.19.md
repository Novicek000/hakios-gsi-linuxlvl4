# Building the image for Linux 4.19

How `HackiOS-GSI-4.19-v4-arm64.img` was made, the image that runs on a Xiaomi Mi 10T. The result has no iOS in it: the phone
downloads it from Apple.

**This tree alone is not enough.** The kernel (`kernel.gsi`), the GPU's host and the files of iOS's side are taken, already built,
from the published HackiOS image. What is built here is Android's side and the image itself.

The commands were run on an x86_64 PC with Ubuntu 24.04's tools. They are put together from that build and have not been
run again as a whole from an empty directory. Have some 20 GB free (an estimate).

## 1. Tools

From the distribution: `curl`, `unzip`, `xz`, `openssl`, `perl`, `python3`, `bash` 4 or newer, and `e2fsprogs` (`debugfs`,
`resize2fs`, `e2fsck`; 1.47.0 was used). On Ubuntu:

```sh
sudo apt install curl unzip xz-utils openssl perl python3 e2fsprogs git
```

The rest goes into a directory of its own, `$W`:

```sh
mkdir hackios && cd hackios
export W=$PWD
git clone -b gsi https://github.com/Novicek000/hakios-gsi-linuxlvl4.git

mkdir -p dl tools/{jdk,rust,rust-src,ndk,base,bin} tools/sdk/{platforms,build-tools} tools/x1 tools/x2
cd dl
curl -fL -o base.zip https://dl.google.com/developers/android/cinnamonbun/images/gsi/aosp_arm64-exp-CP2A.260605.012-15430684-8e545e1e.zip
curl -fLO https://dl.google.com/android/repository/android-ndk-r27c-linux.zip
curl -fLO https://dl.google.com/android/repository/platform-36_r02.zip
curl -fLO https://dl.google.com/android/repository/build-tools_r36_linux.zip
curl -fLO https://static.rust-lang.org/dist/rust-1.101.0-x86_64-unknown-linux-gnu.tar.xz
curl -fLO https://static.rust-lang.org/dist/rust-std-1.101.0-aarch64-linux-android.tar.xz
curl -fL -o jdk.tar.gz "https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jdk_x64_linux_hotspot_21.0.13.1_2.tar.gz"
curl -fL "https://android.googlesource.com/platform/external/avb/+/refs/heads/main/avbtool.py?format=TEXT" | base64 -d > avbtool.py

sha256sum -c <<'EOF'
8e545e1e1e977c3b43b4e54a3af463f3e7d1c3177b120e772138334e15f48f75  base.zip
59c2f6dc96743b5daf5d1626684640b20a6bd2b1d85b13156b90333741bad5cc  android-ndk-r27c-linux.zip
37607369a28c5b640b3a7998868d45898ebcb777565a0e85f9acf36f29631d2e  platform-36_r02.zip
5d9ac77fb6ff43d9da518a337b4fcf8f9097113df531d99ccefe80ef7ce8250b  build-tools_r36_linux.zip
1ca5a637c974ee38f38baf6d2bc697d87dc9c221579982d00b44a179f67a8858  rust-1.101.0-x86_64-unknown-linux-gnu.tar.xz
6ab270a5352bf2eeeda50cb0071251e311f9c53f44614b13e85c91e1b55bef71  rust-std-1.101.0-aarch64-linux-android.tar.xz
bb8a93f9ae6e7a693b2b721e85dbeff26ae1a77447985a8d7afcdd9c7cf6222e  jdk.tar.gz
e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b  avbtool.py
EOF

cd ../tools
tar xzf ../dl/jdk.tar.gz -C jdk --strip-components=1
unzip -q ../dl/android-ndk-r27c-linux.zip -d ndk
unzip -q ../dl/platform-36_r02.zip -d x1 && mv x1/* sdk/platforms/android-36
unzip -q ../dl/build-tools_r36_linux.zip -d x2 && mv x2/* sdk/build-tools/36.0.0
for f in ../dl/rust-*.tar.xz; do tar xJf "$f" -C rust-src; done
for d in rust-src/*/; do "$d/install.sh" --prefix="$PWD/rust" --disable-ldconfig; done
install -m 755 ../dl/avbtool.py bin/avbtool
unzip -q ../dl/base.zip -d base
```

`base.zip` is Google's `aosp_arm64` of Android 17, `CP2A.260605.012`. `avbtool.py` is the newest one of AOSP, so its sum may have
changed since.

## 2. What comes from the published image

Download `HackiOS-GSI-iOS27.2-arm64.img.xz` into `$W` ([the link](install.md#download)). Google Drive sometimes refuses a
download because of its limit and gives a small web page in the file's place: the first sum below tells.

```sh
cd "$W"
echo "1e0526052f11eb77bb7e532b631625b4518a0ae8a1a997cbc290d659fa3ee5b5  HackiOS-GSI-iOS27.2-arm64.img.xz" | sha256sum -c
xz -T0 -dc HackiOS-GSI-iOS27.2-arm64.img.xz > published.img
B=$W/hakios-gsi-linuxlvl4/build/gsi
mkdir -p "$B"/{1-kernel,3-gpu,4-darwin}
debugfs -R "dump /system/darwin/kernel.gsi $B/1-kernel/kernel.gsi" published.img
debugfs -R "dump /system/bin/darwin-gpud $B/3-gpu/darwin-gpud" published.img
debugfs -R "dump /system/darwin/arcturus $B/3-gpu/arcturus" published.img
for f in flashboot.apfs root26-ios.apfs recipe sums; do
  debugfs -R "dump /system/darwin/$f $B/4-darwin/$f" published.img
done
(cd "$B" && sha256sum -c <<'EOF'
3d47a5e00c0ca5d06384ce3698072189842089d3f1aa5519e1e544bebccd42e7  1-kernel/kernel.gsi
c204b203cd1d0ef3b5b03d5614a08e879f6398cd98ef22691bb056fadd744d89  3-gpu/arcturus
69f47bfb8839a6364970f593db825c7bafd14c91a0949c9b7da0c0b2a19d1864  3-gpu/darwin-gpud
923a6ead9c23e59a3601f0f11ade187260adff922812746a129a4b966df4c65a  4-darwin/flashboot.apfs
f1ea330d2f0c1d6ee333686912eda37cff12a6d589767b42b5433c00392b25af  4-darwin/recipe
8d237393ebe44fab19bf0a4b5cb83eccee484290d498bb1da35f0bd4857fe162  4-darwin/root26-ios.apfs
06480d5acf336ea59def6c2b09fdda017f5202abf071d34cefd471b31ab17531  4-darwin/sums
EOF
)
```

A layer whose files are in its directory counts as made. The kernel's sources are in `HackiOS-GSI-source.tar.xz`
([README](../../README.md#the-kernel)).

## 3. The image

```sh
T=$W/tools
export JAVA_HOME=$T/jdk ANDROID_NDK=$T/ndk/android-ndk-r27c ANDROID_HOME=$T/sdk
export PATH=$T/bin:$T/jdk/bin:$T/rust/bin:$PATH
export GSI_BASE=$T/base/system.img GSI_IOS=phone GSI_GPU=arcturus

cd "$W/hakios-gsi-linuxlvl4"
gsi/build.sh check base host image
gsi/build.sh host image
gsi/build.sh verify                # 119 checks, all as they should be

cd "$W"
cp hakios-gsi-linuxlvl4/build/gsi/5-image/system.img HackiOS-GSI-4.19-arm64.img
xz -T0 --check=crc64 -k HackiOS-GSI-4.19-arm64.img
```

- `HackiOS-GSI-4.19-arm64.img.xz` is what DSU Sideloader takes: [how to install it](../../README.md#install-on-a-xiaomi-mi-10t).
- Do not run `gsi/build.sh gpu`, `gsi/build.sh darwin` or `gsi/build.sh` with no layer named: those layers are the published image's here,
  and building them needs an IPSW and more tools. A `check` of all layers says what those two lack; that is expected.
- `no libvulkan_freedreno.so ... an image without it` is expected too.
- The first build makes a key, `build/gsi/avb.pem`. Keep it for later builds and do not publish it. As everyone has a key of
  their own, no two builds have the same SHA-256.
