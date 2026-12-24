-- Run locally on a saved Perfetto scheduling trace. Keep trace-clock ns.
SELECT p.upid, s.utid, t.name AS thread, s.ts, s.dur, s.state
FROM thread_state AS s
JOIN thread AS t ON t.utid = s.utid
JOIN process AS p ON p.upid = t.upid
WHERE p.name = 'com.rexauto.port.harbour:game' AND s.dur > 0
ORDER BY s.ts, s.utid;
