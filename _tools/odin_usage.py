"""Summarize Odin process CPU and KGSL point samples alongside a timed window."""
import argparse
import math
from pathlib import Path
import statistics
import subprocess
import time

from measure import PACKAGE


def summarize(text, cores=8, hz=100, max_mhz=None):
    if cores <= 0 or hz <= 0:
        raise ValueError("invalid core count or tick rate")
    previous = None
    cpu, gpu, clocks, thermal = [], [], [], []
    width = None
    for line in text.splitlines():
        fields = line.split()
        if width is None:
            width = len(fields)
        if len(fields) != width or width not in (5, 7) or fields[4] != "%":
            raise ValueError("missing usage counters")
        stamp = float(fields[0])
        ticks = int(fields[1]) + int(fields[2])
        busy = int(fields[3])
        if not math.isfinite(stamp) or ticks < 0 or not 0 <= busy <= 100:
            raise ValueError("invalid usage sample")
        if width == 7:
            clock, status = map(int, fields[5:])
            if clock < 0 or not 0 <= status <= 6:
                raise ValueError("invalid clock or thermal sample")
            clocks.append(clock / 1e6)
            thermal.append(status)
        if previous is not None:
            duration = stamp - previous[0]
            delta = ticks - previous[1]
            if not 0 < duration <= 2 or delta < 0:
                raise ValueError("time gap or counter reset")
            cpu.append(100 * delta / (hz * cores * duration))
            gpu.append(busy)
        previous = stamp, ticks
    if not cpu:
        raise ValueError("need at least two samples")
    extra = (f" | sampled GPU MHz min / median / max {min(clocks):g} / "
             f"{statistics.median(clocks):g} / {max(clocks):g}"
             f" | thermal first / peak / last {thermal[0]} / {max(thermal)} / {thermal[-1]}"
             if clocks else "")
    if clocks and max_mhz is not None:
        if not math.isfinite(max_mhz) or max_mhz <= 0 or max(clocks)>max_mhz:
            raise ValueError("invalid GPU ceiling")
        scaled = [int(busy*mhz/max_mhz) for busy,mhz in zip(gpu,clocks[1:])]
        extra += (f" | clock-weighted GPU % mean / peak {statistics.mean(scaled):.2f}"
                  f" / {max(scaled)} at {max_mhz:g} MHz ceiling")
    return (f"{len(cpu)} intervals | mean / peak CPU % {statistics.mean(cpu):.2f} / {max(cpu):.2f}"
            f" | GPU % {statistics.mean(gpu):.2f} / {max(gpu):.2f}"
            f"{extra}"
            f" | all samples below 30% {max(cpu + gpu) < 30}")


def capture(seconds, conditions=False):
    if not 1 <= seconds <= 600:
        raise ValueError("sample for 1 to 600 seconds")
    def shell(cmd):
        return subprocess.check_output(["adb", "shell", cmd], text=True, timeout=seconds + 15).strip()

    game = PACKAGE + ":game"
    pid = shell("pidof " + game)
    if not pid.isdigit():
        raise ValueError("expected one game PID")
    cores = int(shell("nproc"))
    hz = int(shell("getconf CLK_TCK"))
    sample = """
            read clock < /sys/class/kgsl/kgsl-3d0/gpuclk || exit 1
            thermal=$(dumpsys thermalservice | sed -n 's/^ *Thermal Status: *//p')
            test -n "$thermal" || exit 1
            busy="$busy $clock $thermal"
    """ if conditions else ""
    raw = shell(f"""
        for i in $(seq 0 {seconds}); do
            read stamp rest < /proc/uptime || exit 1
            read stat < /proc/{pid}/stat || exit 1
            set -- ${{stat##*) }}
            busy=$(cat /sys/class/kgsl/kgsl-3d0/gpu_busy_percentage) || exit 1
            {sample}
            echo "$stamp ${{12}} ${{13}} $busy"
            if [ "$i" -lt {seconds} ]; then sleep 1; fi
        done""")
    if shell("pidof " + game) != pid:
        raise ValueError("process changed")
    path = Path(__file__).resolve().parents[1] / ".local" / time.strftime("usage-%Y%m%d-%H%M%S.txt")
    with path.open("x") as out:
        out.write(raw + "\n")
    print(f"{path.name} | {cores} cores | {hz} ticks/s")
    ceiling = None
    if conditions:
        freqs = shell("cat /sys/class/kgsl/kgsl-3d0/gpu_available_frequencies 2>/dev/null || true")
        ceiling = max((int(v) for v in freqs.split() if v.isdigit()),default=0)/1e6 or None
    return summarize(raw, cores, hz, ceiling)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--seconds", type=int)
    source.add_argument("--replay", type=Path, help="Odin 3, eight cores and 100 ticks/s")
    parser.add_argument("--conditions", action="store_true",
                        help="also sample KGSL clock and Android thermal status")
    parser.add_argument("--max-mhz", type=float, help="known GPU frequency ceiling for replay")
    args = parser.parse_args()
    if args.max_mhz is not None and not args.replay:
        parser.error("--max-mhz requires --replay")
    if args.conditions and args.replay:
        parser.error("--conditions requires --seconds, replay detects columns automatically")
    print(capture(args.seconds, args.conditions) if args.seconds is not None
          else summarize(args.replay.read_text(),max_mhz=args.max_mhz))
