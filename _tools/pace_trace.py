"""Align game SurfaceView events and display tokens to a SurfaceFlinger latency capture."""
import argparse
from collections import Counter
from pathlib import Path
from statistics import median

from harbour_frames import latency_rows

SECOND = 1_000_000_000


def clock_offset(values):
    if len(values) < 2 or max(values)-min(values) > 1_000_000:
        raise ValueError("missing or unstable MONOTONIC to trace clock offset")
    return int(median(values))


def unique_matches(stamps, events, tolerance=1_000_000):
    """Match only unambiguous endpoints, with timestamps in nanoseconds."""
    matches = {}
    used = set()
    for t in stamps:
        candidates = [i for i, end in enumerate(events) if abs(end-t) <= tolerance]
        if len(candidates) == 1:
            i = candidates[0]
            if i in used:
                raise ValueError("display endpoint reused")
            used.add(i)
            matches[t] = i
    return matches


def timing_groups(gaps, expected, period):
    """Classify intervals by display deadlines, without inferring app frame identity."""
    grouped = Counter()
    for x, y, ready in gaps:
        if x not in expected or y not in expected:
            continue
        planned = expected[y]-expected[x]
        multiple = round(planned/period)
        if multiple not in (1, 2) or abs(planned-multiple*period) > period/10:
            continue
        if ready is None:
            relation = "unknown"
        elif ready > expected[x]+period:
            relation = "after target"
        elif ready > expected[x]+period*3/4:
            relation = "last quarter"
        else:
            relation = "earlier"
        grouped[multiple, y-x > 50_000_000, relation] += 1
    return grouped


def analyze(tp, gaps):
    offsets = [r.delta for r in tp.query(
        "SELECT ts-clock_value delta FROM clock_snapshot WHERE clock_name='MONOTONIC'")]
    offset = clock_offset(offsets)
    lo, hi = gaps[0][0]+offset, gaps[-1][1]+offset
    bounds = list(tp.query("SELECT start_ts, end_ts FROM trace_bounds"))[0]
    if lo < bounds.start_ts or hi > bounds.end_ts:
        raise ValueError("trace does not cover the presentation window")
    loss = [r.name for r in tp.query(
        "SELECT name FROM stats WHERE value>0 AND (severity='data_loss' OR name LIKE '%overrun%')")]
    if loss:
        raise ValueError("check trace data loss: " + ", ".join(loss))
    print("Clock anchors", len(offsets), "offset spread ns", max(offsets)-min(offsets))
    frames = list(tp.query(f"""
        SELECT display_frame_token token,ts+dur finish,jank_type jank,present_type kind
        FROM actual_frame_timeline_slice
        WHERE layer_name IS NULL AND dur>0 AND ts+dur BETWEEN {lo-1000000} AND {hi+1000000}
        ORDER BY finish"""))
    ends = [r.finish-offset for r in frames]
    stamps = [gaps[0][0]]+[y for _, y, _ in gaps]
    matches = unique_matches(stamps, ends)
    print("All display endpoints near game presents", len(matches), "of", len(stamps))
    deadlines = {}
    for row in tp.query(f"""
        SELECT display_frame_token token,ts+dur finish
        FROM expected_frame_timeline_slice
        WHERE layer_name IS NULL AND dur>0 AND ts BETWEEN {lo-SECOND} AND {hi}"""):
        if row.token in deadlines:
            raise ValueError("ambiguous expected display token")
        deadlines[row.token] = row.finish-offset
    expected = {t: deadlines[frames[i].token] for t,i in matches.items()
                if frames[i].token in deadlines}
    print("Display endpoints with expected timestamps", len(expected))
    print("Planned 30 FPS periods, actual >50ms, readiness vs first target")
    for key, n in sorted(timing_groups(gaps, expected, SECOND/30).items()):
        print(key, n)
    print("Display jank by 120 Hz cycles", Counter(
        (round((y-x)*120/SECOND), frames[matches[y]].jank) for x,y,_ in gaps if y in matches))
    waits = [row.finish-offset for row in tp.query(f"""
        SELECT s.ts+s.dur finish FROM slice s
        JOIN thread_track tt ON tt.id=s.track_id JOIN thread t USING(utid)
        JOIN process p USING(upid)
        WHERE p.name='com.rexauto.port.harbour:game'
        AND s.name LIKE 'waiting for GPU completion %' AND s.dur>0
        AND s.ts BETWEEN {lo-SECOND} AND {hi}""")]
    ready = [r for _,_,r in gaps if r is not None]
    print("Ready times with unique GPU wait end within 0.5ms",
          len(unique_matches(ready, waits, 500000)), "of", len(ready))
    layers = list(tp.query(f"""
        SELECT layer_name layer,display_frame_token token,surface_frame_token surface,
               ts,dur,present_type kind,jank_type jank
        FROM actual_frame_timeline_slice
        WHERE layer_name LIKE '%SurfaceView%' AND layer_name LIKE '%com.rexauto.port.harbour%'
        AND ts BETWEEN {lo-500000000} AND {hi} ORDER BY ts"""))
    if not layers:
        print("No game SurfaceView timeline. Display timestamps alone do not identify game buffers.")
        return
    print("Game SurfaceView events", len(layers), "distinct layers", len(set(x.layer for x in layers)))
    print("Surface events by present type and jank", Counter((x.kind, x.jank) for x in layers))
    tokens = Counter(x.token for x in layers if x.token is not None)
    print("Endpoint matches with one game event", sum(tokens[frames[i].token] == 1 for i in matches.values()))
    for i, (x, y, _) in enumerate(gaps):
        if y-x <= 50_000_000:
            continue
        if y not in matches:
            print("Gap", i, "no unique display endpoint")
            continue
        event = frames[matches[y]]
        print("Gap", i, "display", event.kind, event.jank, "game events", tokens[event.token])


if __name__ == "__main__":
    from perfetto.trace_processor import TraceProcessor
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    gaps = latency_rows((args.folder/"latency.txt").read_text())[0]
    with TraceProcessor(trace=str(args.trace)) as tp:
        analyze(tp, gaps)
