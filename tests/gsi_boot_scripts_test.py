#!/usr/bin/env python3
"""The GSI's scripts that run before the machine does (gsi/image/fstab.sh, logs.sh), over a phone made of files.

fstab.sh: on which phones /data's encryption is left out of the fstab, that nothing but /data's lines changes, and that
the file stays as it was whenever something fails. logs.sh: what is kept of a boot, its limits, and that it leaves
/metadata its room. The shell is the host's /bin/sh and dash where there is one, mount's bind a copy: what a phone's
toybox, its SELinux and its mount namespaces do is not shown here. FSTAB=FILE: a phone's own fstab gone through as well.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

IMAGE = Path(__file__).resolve().parent.parent / 'gsi/image'
SHELLS = [s for s in ('/bin/sh', shutil.which('dash'), shutil.which('mksh')) if s]
SRC = '/dev/block/bootdevice/by-name/userdata'
F2FS = (SRC + '   /data   f2fs   noatime,nosuid,discard,reserve_root=32768,fsync_mode=nobarrier,inlinecrypt   latemount,wait,check,'
        'formattable,fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt_optimized+wrappedkey_v0,'
        'metadata_encryption=aes-256-xts:wrappedkey_v0,keydirectory=/metadata/vold/metadata_encryption,quota,'
        'reservedsize=128M,sysfs_path=/sys/devices/platform/soc/1d84000.ufshc,checkpoint=fs')
F2FS_NOW = ('/dev/block/mapper/userdata_gsi /data f2fs noatime,nosuid,discard,reserve_root=32768,fsync_mode=nobarrier '
            'latemount,wait,check,formattable,quota,reservedsize=128M,sysfs_path=/sys/devices/platform/soc/1d84000.ufshc,'
            'checkpoint=fs')
EXT4 = SRC + ' /data ext4 noatime,inlinecrypt latemount,wait,fileencryption=ice,wrappedkey,forceencrypt=footer'
EXT4_NOW = '/dev/block/mapper/userdata_gsi /data ext4 noatime latemount,wait'
BEFORE = '''# a comment with /data and wrappedkey_v0 in it
#/dev/x /data f2fs a fileencryption=x:wrappedkey_v0

system   /system   ext4   ro,barrier=1   wait,avb=vbmeta_system,logical,first_stage_mount
/dev/block/by-name/metadata   /metadata   ext4   noatime   wait,check,formattable,wrappedkey,first_stage_mount
'''
AFTER = '''/devices/platform/soc/*.ssusb/*.dwc3/xhci-hcd.*.auto*   auto   auto   defaults   voldmanaged=usbotg:auto
/dev/block/bootdevice/by-name/modem  /vendor/firmware_mnt  vfat  ro,context=u:object_r:firmware_file:s0 wait
'''
HIDL = '<hal format="hidl"><name>android.hardware.keymaster</name></hal>'
AIDL = '<hal format="aidl"><name>android.hardware.security.keymint</name></hal>'


class Phone(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.bin = self.root / 'bin'
        self.put('/dev/kmsg', '')

    def put(self, path, text):
        p = self.root / path[1:]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def program(self, name, text):
        self.put('/bin/' + name, '#!/bin/sh\n' + text + '\n').chmod(0o755)

    def run_(self, shell, script, **env):
        r = subprocess.run([shell, str(IMAGE / script)], capture_output=True, text=True, timeout=60,
                           env={'PATH': f'{self.bin}:/usr/bin:/bin', 'LC_ALL': 'C', **env})
        self.assertEqual((r.returncode, r.stderr), (0, ''), r.stdout)
        return (self.root / 'dev/kmsg').read_text()


class Fstab(Phone):
    def phone(self, text, dsu=True, vintf=HIDL, name='qcom', props='ro.boot.hardware'):
        self.put('/vendor/etc/vintf/manifest.xml', vintf)
        shutil.rmtree(self.root / 'metadata', ignore_errors=True)
        shutil.rmtree(self.root / 'dev/darwin-fstab', ignore_errors=True)
        self.put('/metadata/gsi/dsu/lp_names', 'userdata_gsi,system_gsi')
        if dsu:
            self.put('/metadata/gsi/dsu/booted', '')
        self.put('/did', '')
        self.program('getprop', f'case $1 in {props}) echo {name} ;; esac')
        self.program('chcon', f'echo "chcon $1" >> {self.root}/did')
        self.program('mount', f'echo "mount $1 $2" >> {self.root}/did; cat "$3" > "$4"')
        self.program('umount', f'echo umount >> {self.root}/did')
        self.program('stat', 'case $2 in %C) echo u:object_r:vendor_configs_file:s0 ;; *) exec /usr/bin/stat "$@" ;; esac')
        f = self.put(f'/vendor/etc/fstab.{name}', text)
        f.chmod(0o644)
        return f

    def go(self, shell):
        said = self.run_(shell, 'fstab.sh', DARWIN_FSTAB_ROOT=str(self.root))
        return said, (self.root / 'did').read_text()

    def test_the_phone_that_needs_it(self):
        for shell in SHELLS:
            for data, now in ((F2FS, F2FS_NOW), (F2FS + '\n' + EXT4, F2FS_NOW + '\n' + EXT4_NOW),
                              (EXT4 + '\n' + F2FS, EXT4_NOW + '\n' + F2FS_NOW)):
                f = self.phone(BEFORE + data + '\n' + AFTER)
                said, did = self.go(shell)
                self.assertEqual(f.read_text(), BEFORE + now + '\n' + AFTER)
                self.assertIn('NOT encrypted', said)
                self.assertEqual(did, 'chcon u:object_r:vendor_configs_file:s0\nmount -o bind\n')
                copy, = (self.root / 'dev/darwin-fstab').iterdir()
                self.assertEqual(copy.stat().st_mode & 0o777, 0o644)

    def test_a_last_line_without_its_end(self):
        for shell in SHELLS:
            f = self.phone(BEFORE + F2FS)
            self.go(shell)
            self.assertEqual(f.read_text(), BEFORE + F2FS_NOW + '\n')

    def test_the_name_of_the_file(self):
        for shell in SHELLS:
            for prop in ('ro.boot.fstab_suffix', 'ro.hardware', 'ro.boot.hardware.platform'):
                f = self.phone(F2FS + '\n', name='kona', props=prop)
                self.go(shell)
                self.assertEqual(f.read_text(), F2FS_NOW + '\n', prop)

    def test_named_twice_is_done_once(self):
        for shell in SHELLS:
            self.phone(F2FS + '\n', props='*')
            self.assertEqual(self.go(shell)[1].count('mount'), 1)

    def test_what_is_left_alone(self):
        whole = BEFORE + F2FS + '\n' + AFTER
        plain = whole.replace('+wrappedkey_v0', '').replace(':wrappedkey_v0,key', ',key')
        for shell in SHELLS:
            for why, text, more in (('no DSU runs', whole, {'dsu': False}), ('has KeyMint', whole, {'vintf': HIDL + AIDL}),
                                    ('no keymaster over HIDL', whole, {'vintf': ''}), ('no fstab with a wrapped key', plain, {}),
                                    ('no fstab with a wrapped key', BEFORE + AFTER, {}), ('no fstab', whole, {'props': 'none'})):
                f = self.phone(text, **more)
                said, did = self.go(shell)
                self.assertIn(why, said.splitlines()[-1])
                self.assertEqual((f.read_text(), did), (text, ''), why)
            f = self.phone(whole)
            self.put('/metadata/gsi/dsu/lp_names', 'system_gsi')
            self.assertIn('no userdata of its own', self.go(shell)[0])
            self.assertEqual(f.read_text(), whole)

    def test_what_fails_changes_nothing(self):
        for shell in SHELLS:
            for name, body, why in (('chcon', 'exit 1', 'owner, mode and label'), ('chown', 'exit 1', 'owner, mode and label'),
                                    ('mount', 'exit 1', 'could not be bound'), ('mkdir', 'exit 1', 'no copy could be made'),
                                    ('mount', 'exit 0', 'taken off again')):
                f = self.phone(BEFORE + F2FS + '\n')
                self.program(name, body)
                said, _ = self.go(shell)
                (self.bin / name).unlink()
                self.assertIn(why, said.splitlines()[-1])
                self.assertEqual(f.read_text(), BEFORE + F2FS + '\n', name)

    @unittest.skipUnless(os.environ.get('FSTAB'), "no phone's fstab given (FSTAB=FILE)")
    def test_a_phones_own(self):
        text = Path(os.environ['FSTAB']).read_text()
        for shell in SHELLS:
            f = self.phone(text)
            self.assertIn('NOT encrypted', self.go(shell)[0])
            changed = [(a, b) for a, b in zip(text.splitlines(), f.read_text().splitlines(), strict=True) if a != b]
            self.assertTrue(changed)
            for was, now in changed:
                self.assertEqual(was.split()[1], '/data')
                self.assertNotRegex(now, 'crypt|wrappedkey|keydirectory|by-name')
                self.assertEqual(len(now.split()), 5)
            print('\n' + '\n'.join(now for _, now in changed), file=sys.stderr)


class Logs(Phone):
    def setUp(self):
        super().setUp()
        self.d = self.root / 'metadata/darwin'
        self.d.mkdir(parents=True)
        self.free(9000)
        self.program('logcat', 'while [ "$1" != -f ]; do shift; done; echo "$@" > "$2"; exec sleep 5')
        self.program('fsync', 'exit 0')

    def free(self, kb):
        self.program('df', f'echo "Filesystem 1K-blocks Used Available Use% Mounted on"; echo "/dev/x 11000 1 {kb} 1% /metadata"')

    def go(self, shell, turns=2):
        return self.run_(shell, 'logs.sh', DARWIN_LOGS_ROOT=str(self.root), DARWIN_LOGS_TURNS=str(turns))

    def names(self):
        return sorted(p.name for p in self.d.iterdir())

    def test_a_boot_and_the_one_before(self):
        for shell in SHELLS:
            for p in self.d.iterdir():
                p.unlink()
            self.put('/data/local/tmp/darwin/install.log', 'x' * 300000 + 'the end')
            self.put('/data/local/tmp/darwin/console.log', '')
            self.put('/metadata/darwin/boot.log', "klog's")
            self.go(shell)
            self.assertEqual(self.names(), ['boot.log', 'install.log', 'logcat.log'])
            kept = (self.d / 'install.log').read_text()
            self.assertEqual((len(kept), kept[-7:]), (256 * 1024, 'the end'))
            self.assertIn('-r 512 -n 1', (self.d / 'logcat.log').read_text())
            self.assertEqual((self.d / 'install.log').stat().st_mode & 0o777, 0o600)
            self.go(shell)
            self.assertEqual(self.names(), ['boot.log', 'install.log', 'logcat.log', 'prev-install.log', 'prev-logcat.log'])
            self.go(shell)
            self.assertEqual(len(self.names()), 5, 'one boot before, not more')

    def test_the_room_of_the_phones_own_system(self):
        self.put('/data/local/tmp/darwin/install.log', 'said')
        for shell in SHELLS:
            for kb, kept in ((4095, []), (4200, []), (4400, ['install.log']), (5200, ['install.log', 'logcat.log'])):
                for p in self.d.iterdir():
                    p.unlink()
                self.put('/metadata/darwin/boot.log', "klog's")
                (self.root / 'dev/kmsg').write_text('')
                self.free(kb)
                said = self.go(shell)
                self.assertEqual(self.names(), ['boot.log', *kept], kb)
                self.assertEqual('KB free' in said, 'logcat.log' not in kept)


if __name__ == '__main__':
    unittest.main()
