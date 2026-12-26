#!/system/bin/sh
# Darwin GSI: the phone's fstab without /data's encryption, where this system cannot have the key for it. init runs it in
# early-fs (mkgsi.sh puts that into init.rc), before vold starts and before the vendor's mount_all reads the file.
#
# A Qualcomm phone with keymaster@4.x (HIDL) and wrappedkey_v0 in its fstab has /data's key wrapped by its keymaster, which
# makes such a key only when asked with a tag of Qualcomm's (FBE_ICE); a ROM's vold and libkm_compat ask so, Google's do
# not: "exportKey returned service specific error: -17", /data stays read-only and nothing that needs it starts (a Mi 10T,
# doc/gsi/gsi-internals.md). There the GSI's own /data, DSU's userdata_gsi, is NOT ENCRYPTED: this says so in the log.
#
# A copy of the fstab, in memory, is bound over the file; the vendor's partition is not written. Only in a running DSU,
# only with such an fstab and such a keymaster. Only /data's lines change, and they name userdata_gsi themselves:
# libfstab puts it there in a DSU whatever the file says, and if it ever did not, the phone's own userdata -- which looks
# empty to who has no key, and would be formatted -- is still not what is named. Whatever goes wrong, the file stays
# as it was. (DARWIN_FSTAB_ROOT: the root of a test's phone.)
set -f
umask 077
R=${DARWIN_FSTAB_ROOT:-}
DSU=$R/metadata/gsi/dsu
OUT=$R/dev/darwin-fstab

say() { echo "darwin-fstab: $*" > $R/dev/kmsg; }

# what is left of the comma list $1 without the encryption's
without() {
	left=
	IFS=,
	for o in $1; do
		case $o in
		fileencryption | fileencryption=* | metadata_encryption | metadata_encryption=* | keydirectory=* | \
		    forceencrypt | forceencrypt=* | forcefdeorfbe | forcefdeorfbe=* | encryptable | encryptable=* | \
		    inlinecrypt | wrappedkey) ;;
		*) left=$left${left:+,}$o ;;
		esac
	done
	unset IFS
	echo "${left:-defaults}"
}

# the fstab $1, /data's lines changed
changed() {
	while IFS= read -r line || [ -n "$line" ]; do
		set -- "$1" $line
		case ${2:-#} in
		'#'*) ;;
		*)
			if [ "${3:-}" = /data ] && [ $# -ge 6 ]; then
				line="/dev/block/mapper/userdata_gsi /data $4 $(without "$5") $(without "$6")"
			fi
			;;
		esac
		printf '%s\n' "$line"
	done < "$1"
}

# whether a line of /data's in $1 has its key wrapped
wrapped() {
	while IFS= read -r line || [ -n "$line" ]; do
		set -- $line
		case ${1:-#} in '#'*) continue ;; esac
		[ "${2:-}" = /data ] || continue
		case ${5:-} in *wrappedkey_v0*) return 0 ;; esac
	done < "$1"
	return 1
}

one() { # FSTAB
	new=$OUT/$(echo "${1#$R}" | tr / _)
	mkdir -p $OUT && changed "$1" > "$new" && [ -s "$new" ] || { say "$1: no copy could be made: left as it is"; return; }
	# (as many lines, and none of /data's with a wrapped key)
	if [ "$(wc -l < "$new")" -lt "$(wc -l < "$1")" ] || wrapped "$new"; then
		say "$1: the copy is not what it should be: left as it is"
		return
	fi
	# (who may read it, as the file's: init, the vendor's init and vold read it by its label)
	label=$(stat -c %C "$1") && chown "$(stat -c %u:%g "$1")" "$new" && chmod "$(stat -c %a "$1")" "$new" &&
	    chcon "$label" "$new" || { say "$1: the copy could not be given its owner, mode and label: left as it is"; return; }
	mount -o bind "$new" "$1" || { say "$1: the copy could not be bound over it: left as it is"; return; }
	if cmp -s "$new" "$1"; then
		say "$1: this system cannot have this phone's wrapped key (keymaster over HIDL): the GSI's /data is NOT encrypted"
	else
		umount "$1"
		say "$1: the copy is not what is read there: taken off again"
	fi
}

# (the file by which libfstab itself knows a running DSU, and the names it goes by)
[ -e $DSU/booted ] || { say "no DSU runs: nothing changed"; exit 0; }
case ",$(cat $DSU/lp_names 2> /dev/null)," in
*,userdata_gsi,*) ;;
*) say "the DSU has no userdata of its own: nothing changed"; exit 0 ;;
esac
if grep -rqs 'android\.hardware\.security\.keymint' $R/vendor/etc/vintf $R/odm/etc/vintf; then
	say "the phone has KeyMint: nothing changed"
	exit 0
fi
grep -rqs 'android\.hardware\.keymaster' $R/vendor/etc/vintf $R/odm/etc/vintf || {
	say "no keymaster over HIDL: nothing changed"
	exit 0
}

seen=' ' n=0
for name in $(getprop ro.boot.fstab_suffix) $(getprop ro.boot.hardware) $(getprop ro.hardware) \
    $(getprop ro.boot.hardware.platform); do
	for dir in /odm/etc /vendor/etc; do
		f=$(readlink -f $R$dir/fstab.$name) && [ -f "$f" ] || continue
		case $seen in *" $f "*) continue ;; esac
		seen="$seen$f "
		wrapped "$f" || continue
		n=$((n + 1))
		one "$f"
	done
done
[ $n != 0 ] || say "no fstab with a wrapped key for /data: nothing changed"
exit 0
