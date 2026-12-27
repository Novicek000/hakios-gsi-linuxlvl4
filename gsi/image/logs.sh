#!/system/bin/sh
# Darwin GSI: what the kernel's log (klog.c) does not say of a boot, into /metadata/darwin, where the phone's own system
# reads it afterwards (gsi/install.sh logs), as the GSI's /data is closed to it: Android's log (keystore, vold and the
# vendor's services say there what fails), and the ends of start.sh's, the installer's and darwin-launcher's own. darwin.rc
# starts it in post-fs, before /data is mounted: a boot that waits for /data for ever is in it too.
#
# /metadata is small (11 MB on a Mi 10T) and the phone's own system needs it to start, so each file has its limit --
# Android's log 2 x 512 KB, each end 256 KB, all of it once more for the boot before (prev-...): 3.5 MB at most, beside
# klog's 3 MB -- and nothing is written that would leave less than KEEP_KB free: the boot before goes first.
# (The logs may name Wi-Fi networks: root's alone. DARWIN_LOGS_ROOT, DARWIN_LOGS_TURNS: a test's.)
umask 077
R=${DARWIN_LOGS_ROOT:-}
D=$R/metadata/darwin
FROM=$R/data/local/tmp/darwin
KEEP_KB=4096
CAT_KB=512
END_KB=256
turns=${DARWIN_LOGS_TURNS:-}

say() { echo "darwin-logs: $*" > $R/dev/kmsg; }
free_kb() { set -- $(df -k $R/metadata | tail -1); echo "${4:-0}"; }
forget() { for old in logcat.log.1 logcat.log start.log install.log console.log; do rm -f "${D:?}/prev-$old"; done; }
# whether $1 KB may be written; the boot before is given up for them
room() {
	[ "$(free_kb)" -ge $((KEEP_KB + $1)) ] && return 0
	forget
	[ "$(free_kb)" -ge $((KEEP_KB + $1)) ]
}

mkdir -p $D || { say "no $D"; exit 1; }
forget
for f in logcat.log.1 logcat.log start.log install.log console.log; do
	[ -f $D/$f ] && mv -f $D/$f $D/prev-$f
done

cat_pid= cat_tries=0
android() {
	[ -n "$cat_pid" ] && kill -0 $cat_pid 2> /dev/null && return
	# (logd may not listen yet; one that never does is not asked for ever)
	[ $cat_tries -lt 20 ] || return
	cat_tries=$((cat_tries + 1))
	room $((2 * CAT_KB)) || { cat_tries=20; say "/metadata has $(free_kb) KB free: Android's log is not kept"; return; }
	logcat -b all -v threadtime -f $D/logcat.log -r $CAT_KB -n 1 2> /dev/null &
	cat_pid=$!
}
# the end of $1, when it is not what it was
end() {
	now=$(stat -c %s:%Y $FROM/$1 2> /dev/null) && [ "${now%%:*}" != 0 ] || return
	eval "was=\${was_${1%.log}:-}"
	[ "$now" != "$was" ] && room $END_KB || return
	tail -c $((END_KB * 1024)) $FROM/$1 > $D/end.part && mv -f $D/end.part $D/$1 && eval "was_${1%.log}=\$now"
}

n=0
while [ -z "$turns" ] || [ $n -lt $turns ]; do
	android
	for f in start.log install.log console.log; do end $f; done
	if [ "$(free_kb)" -lt $KEEP_KB ]; then
		forget
		if [ "$(free_kb)" -lt $KEEP_KB ]; then
			[ -n "$cat_pid" ] && kill $cat_pid 2> /dev/null
			say "/metadata has $(free_kb) KB free: no more is kept"
			exit 0
		fi
	fi
	# (on the flash soon: a boot that fails ends with the power key held)
	fsync $D/*.log 2> /dev/null
	n=$((n + 1))
	if [ -n "$turns" ]; then sleep 0.1; elif [ $n -lt 200 ]; then sleep 3; else sleep 60; fi
done
[ -n "$cat_pid" ] && kill $cat_pid 2> /dev/null
exit 0
