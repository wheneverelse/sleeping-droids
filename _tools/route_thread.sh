#!/bin/bash
# Optional last-CPU samples for the TID emitting HarbourGPU in this launch.
set -eu
d=${1:?expected a private route folder}
test -d "$d"
pkg=com.rexauto.port.harbour
pid=$(adb shell pidof "$pkg:game")
[[ "$pid" =~ ^[0-9]+$ ]]
tid=$(adb logcat -d --pid="$pid" -v threadtime -t 200 -s HarbourGPU:E |
    awk '$5 == "E" && $6 == "HarbourGPU:" {thread=$4} END {print thread}')
[[ "$tid" =~ ^[0-9]+$ ]]
set -C
# Remove the process name (which can include spaces). Fields 14,15 and 39
# become 13,14 and 38 after prepending the uptime sample.
adb shell "while [ \"\$(pidof $pkg:game)\" = '$pid' ]; do
 read t _ </proc/uptime
 read line </proc/$pid/task/$tid/stat || break
 allowed=unknown
 while read key mask; do
   if [ \"\$key\" = Cpus_allowed_list: ]; then allowed=\$mask; break; fi
 done </proc/$pid/task/$tid/status
 echo \"\$t \${line##*) } \$allowed\"
 sleep 0.25
done" | awk -v masks="$d/allowed.txt" 'NF >= 39 {print $1,$NF > masks; print $1,$38,$13+$14}' >"$d/command.txt"
