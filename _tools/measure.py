"""Measure presented SurfaceView frame intervals while the game is running."""
import argparse
import math
import shlex
import subprocess
import time

PACKAGE = "com.rexauto.port.harbour"


def shell(*args):
    return subprocess.check_output(["adb", "shell", *args], text=True).strip()


def sample(seconds):
    timestamps = set()
    baseline = None
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        layers = shell("dumpsys", "SurfaceFlinger", "--list").splitlines()
        surfaces = [name for name in layers if PACKAGE in name and "SurfaceView" in name and "(BLAST)" in name]
        for layer in surfaces:
            if layer.startswith("RequestedLayerState{"):
                layer = layer.split("{", 1)[1].split(" parentId=")[0].rstrip("}")
            rows = shell("dumpsys", "SurfaceFlinger", "--latency", shlex.quote(layer)).splitlines()
            times = set()
            for row in rows[1:]:
                fields = row.split()
                if len(fields) == 3 and fields[1].isdigit():
                    present = int(fields[1])
                    if 0 < present < 2**63 - 1:
                        times.add(present)
            if times:
                if baseline is None:
                    baseline = max(times)
                timestamps.update(t for t in times if t >= baseline)
                break
        time.sleep(0.7)
    frames = sorted(timestamps)
    if len(frames) < 2:
        raise SystemExit("No usable presentation timestamps from SurfaceFlinger")
    intervals = [(end - start) / 1e6 for start, end in zip(frames, frames[1:])]
    elapsed = sum(intervals) / 1000
    print(f"{len(intervals)} intervals over {elapsed:.2f}s, {len(intervals)/elapsed:.2f} presented fps")
    ordered = sorted(intervals)
    for p in (50, 95, 99):
        print(f"p{p} {ordered[math.ceil(p*len(ordered)/100)-1]:.2f} ms")
    print(f"Intervals over 50.5 ms: {sum(ms > 50.5 for ms in intervals)}")
    for line in shell("dumpsys", "meminfo", PACKAGE).splitlines():
        if "TOTAL PSS" in line:
            print(line.strip())
    for line in shell("dumpsys", "thermalservice").splitlines():
        if "Thermal Status:" in line:
            print(line.strip())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=30)
    sample(parser.parse_args().seconds)
