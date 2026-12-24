"""Read-only Harbour game PID and BLAST sampler. Writes only under .local."""
import argparse
from contextlib import contextmanager, nullcontext
from pathlib import Path
import shlex
import subprocess
import time

from frame_cost import parse, summarize
from harbour_frames import latency_rows, present_summary
from harbour_targets import merge_snapshots
from measure import PACKAGE

GAME = PACKAGE + ":game"
PRIVATE = Path(__file__).resolve().parents[1] / ".local"


def shell(*args):
    return subprocess.check_output(["adb", "shell", *args], text=True, timeout=8).strip()


def select_layer(listing):
    candidates = set()
    for line in listing.splitlines():
        if line.startswith("RequestedLayerState{"):
            line = line.split("{", 1)[1].split(" parentId=")[0].rstrip("}")
        if PACKAGE + "/" in line and "SurfaceView" in line and "(BLAST)" in line:
            candidates.add(line)
    if len(candidates) != 1:
        raise ValueError(f"expected one Harbour BLAST SurfaceView, found {len(candidates)}")
    return candidates.pop()


def combine(raw):
    # The first ring only sets the baseline. A repeated snapshot does not
    # produce another frame. Require overlap to reject lost history.
    times = merge_snapshots(raw)
    first = latency_rows(raw[0])[0][-1][1]
    measured = times[times.index(first):]
    if len(measured) < 3:
        raise ValueError("too few new presents")
    ready = {}
    for snapshot in raw:
        for _, b, r in latency_rows(snapshot)[0]:
            if r is not None:
                ready[b] = r if b not in ready or ready[b] == r else 0
    return raw[0].strip().splitlines()[0] + "\n" + "".join(
        f"0 {b} {ready.get(b, 0)}\n" for b in measured)


@contextmanager
def probes(folder, pid):
    with (folder / "cost.log").open("w") as log:
        proc = subprocess.Popen(["adb", "logcat", "--pid=" + pid, "-T", "1",
                                 "-v", "threadtime", "-s", "HarbourProbe:W",
                                 "HarbourCost:W", "HarbourFrames:I",
                                 "HarbourSubmit:E", "HarbourGuest:E",
                                 "HarbourWidth:E", "HarbourMap:E", "HarbourGPU:E", "HarbourPresent:E"], stdout=log)
        try:
            yield proc
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def capture(seconds, display_only=False, gpu=False):
    pid = shell("pidof", GAME)
    if not pid.isdigit():
        raise ValueError("expected one Harbour game PID")
    layer = select_layer(shell("dumpsys", "SurfaceFlinger", "--list"))
    folder = PRIVATE / ("cost-" + time.strftime("%Y%m%d-%H%M%S"))
    folder.mkdir()
    print(f"Saving to .local/{folder.name}", flush=True)
    raw = []
    with (nullcontext() if display_only else probes(folder, pid)) as proc:
        until = time.monotonic() + seconds
        while True:
            if proc is not None and proc.poll() is not None:
                raise ValueError("PID logcat ended early")
            data = shell("dumpsys", "SurfaceFlinger", "--latency", shlex.quote(layer))
            (folder / f"snapshot-{len(raw):04}.txt").write_text(data + "\n")
            raw.append(data)
            if time.monotonic() >= until:
                break
            time.sleep(0.5)
        if pid != shell("pidof", GAME) or layer != select_layer(
                shell("dumpsys", "SurfaceFlinger", "--list")):
            raise ValueError("game PID or layer changed")
    data = combine(raw)
    (folder / "latency.txt").write_text(data)
    print(present_summary(data))
    if display_only:
        return
    log = (folder / "cost.log").read_text(errors="replace")
    if gpu:
        import gpu_spans
        gaps = latency_rows(data)[0]
        print(gpu_spans.summarize(gpu_spans.select(log, gaps[0][0], gaps[-1][1])))
        print(gpu_spans.presentation(log, gaps))
        return
    rows = parse(log)
    if not rows:
        raise ValueError("no HarbourCost events, check HarbourProbe in full game PID logcat")
    print(summarize(rows, latency_rows(data)[0]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=32)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--gpu", action="store_true", help="read retired GPU spans from gpu30 or gpupass30")
    modes.add_argument("--display-only", action="store_true",
                        help="require stable PID and layer, skip logcat and native counters")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 600:
        parser.error("seconds must be between 1 and 600")
    try:
        capture(args.seconds, args.display_only, args.gpu)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.error(str(error))
