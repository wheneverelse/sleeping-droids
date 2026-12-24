#!/bin/bash
# Sidecar for the two-leg route harness. Run before the intro finishes.
# Supply the route folder used for selection.log and sync. No settings writes.
set -eu
d=${1:?expected a private route folder}
test -d "$d"
pkg=com.rexauto.port.harbour
pid=$(adb shell pidof "$pkg:game")
[[ "$pid" =~ ^[0-9]+$ ]]
set -C
adb shell "while [ \"\$(pidof $pkg:game)\" = '$pid' ]; do
 read t _ </proc/uptime
 read online </sys/devices/system/cpu/online
 read gpu </sys/class/kgsl/kgsl-3d0/gpuclk || exit 1
 read lo </sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq || exit 1
 read hi </sys/devices/system/cpu/cpufreq/policy6/scaling_cur_freq || hi=0
 echo \"\$t \$online \$lo \$hi \$gpu\"
 sleep 0.25
done" >"$d/clock.txt" 2>"$d/clock.err" &
clock_reader=$!
trap 'kill "$clock_reader" 2>/dev/null || true' EXIT
adb shell "while [ \"\$(pidof $pkg:game)\" = '$pid' ]; do
 read t _ </proc/uptime
 echo \"t \$t\"
 grep '^cpu[0-7] ' /proc/stat
 sleep 0.5
done" >"$d/load.txt"
wait "$clock_reader"
trap - EXIT
