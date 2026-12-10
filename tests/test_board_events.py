"""Behavior of the shared board SSE feed through its HTTP and subscriber interfaces."""

from __future__ import annotations

from functools import partial
import os
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import monitor
from board_events import BoardEvents, sample_interval
from board_ui import BOARD_HTML, BoardRequestHandler, _board_snapshot
from local_http import LocalHTTPServer
from monitor import ForgeSnapshotCache


def read_frame(response):
    lines = []
    while True:
        line = response.readline()
        if not line:
            raise EOFError("SSE closed")
        if line == b"\n":
            return b"".join(lines)
        lines.append(line)


def read_event(response, *, include_heartbeat=False, timeout=4):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        frame = read_frame(response)
        if not frame.startswith(b":"):
            event, data = frame.decode().splitlines()
            name = event.removeprefix("event: ")
            if include_heartbeat or name != "heartbeat":
                return name, json.loads(data.removeprefix("data: "))
    raise TimeoutError("no SSE data event")


class TestBoardEvents(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node is required for board reconciliation checks")
    def test_reconnect_applies_local_changes_while_remote_rows_are_pending(self):
        handlers = BOARD_HTML[BOARD_HTML.index("      function retainPendingRemoteRows("):BOARD_HTML.index("      async function fetchSnapshot(")]
        checks = r"""
const assert = require("node:assert/strict");
const state = {
  selectedRepo: "ALL", cleanupRemovedKeys: {}, didAutoInspect: true, didCheckOnboarding: true,
  initialLoadSettled: true, hasLiveSnapshot: true, streamStatus: "reconnecting", receivedSnapshots: 1,
};
function repo(repo_path, issues = [], orphan_changes = [], pending = false) {
  return { repo_path, issues, orphan_changes, local_only_items: [],
    forge_syncing: pending, forge_fetched_at: pending ? 0 : 1 };
}
function snapshot(generated_at, ...repos) {
  return { generated_at, repos, forge_syncing: repos.some(r => r.forge_syncing),
    issues: repos.flatMap(r => r.issues), orphan_changes: repos.flatMap(r => r.orphan_changes) };
}
function issue(issue_number, stage, fields = {}) { return {issue_number, stage, ...fields}; }
const pendingRepo = "/pending";
const remote = issue(7, "待认领");
const remotePR = {number: 30, headRefName: "fix/30-remote"};
const oldLocal = issue(8, "开发中", {worktree: "/old"});
const adopted = issue(9, "待认领");
const adoptedPR = {number: 31, headRefName: "fix/9-adopted"};
state.snapshot = snapshot(1, repo("/other", [issue(42, "待认领")]),
  repo(pendingRepo, [remote, oldLocal, adopted], [remotePR, adoptedPR]), repo("/removed", [issue(77, "待认领")]));
let rendered;
function renderAll() { rendered = state.snapshot; }
function updateActivityTimes() {}
function updateConnectionBadge() {}
const document = {hidden: false};
class EventSource {
  addEventListener(type, fn) { this[type] = fn; }
}
connectStream();
state.stream.onopen();
const local42 = issue(42, "开发中", {worktree: "/42", current_task_status: "in_progress"});
const local9 = issue(9, "开发中", {worktree: "/9", branch: "fix/9-adopted"});
const partial = snapshot(2, repo("/other", [local42]), repo(pendingRepo, [local9], [], true));
state.stream.snapshot({data: JSON.stringify(partial)});
assert.equal(state.streamStatus, "live");
assert.deepEqual(rendered.issues, [local42, local9, remote]);
assert.deepEqual(rendered.orphan_changes, [remotePR]);
assert.deepEqual(rendered.repos[1].issues, [local9, remote]);
assert.deepEqual(partial.issues, [local42, local9]);

const later = {...local42, current_task_status: "done"};
state.stream.snapshot({data: JSON.stringify(snapshot(3, repo("/other", [later]), repo(pendingRepo, [local9], [], true)))});
assert.deepEqual(rendered.issues, [later, local9, remote]);
assert.equal(applySnapshot(partial), false);
state.stream.snapshot({data: JSON.stringify(snapshot(4, repo("/other", [later]), repo(pendingRepo, [local9])))});
assert.deepEqual(rendered.issues, [later, local9]);
assert.deepEqual(rendered.orphan_changes, []);
"""
        result = subprocess.run(["node", "-"], input=handlers + checks, capture_output=True, text=True, timeout=8)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node is required for board manual refresh checks")
    def test_manual_sync_applies_local_snapshot_before_reporting_remote_timeout(self):
        handler = BOARD_HTML[BOARD_HTML.index("      async function fetchSnapshot("):BOARD_HTML.index("      function handleActionClick(")]
        checks = r"""
const assert = require("node:assert/strict");
const state = {snapshot: {stage: "待认领"}};
const requests = [], toasts = [];
const current = {stage: "开发中", local_only: false};
let finishRemote, startRemote;
const remoteStarted = new Promise(resolve => { startRemote = resolve; });
const timeout = setTimeout(() => { throw new Error("manual refresh did not complete"); }, 2000);
function syncHeaderControls() {}
function tr(zh) { return zh; }
function showToast(...args) { toasts.push(args); }
function applySnapshot(snap) { state.snapshot = snap; }
async function fetch(url) {
  requests.push(url);
  if (url === "/api/snapshot?refresh=local") return {ok: true, json: async () => current};
  return new Promise(resolve => { finishRemote = resolve; startRemote(); });
}
(async () => {
  const refresh = fetchSnapshot(true, "/repo");
  await remoteStarted;
  assert.equal(state.snapshot.stage, "开发中");
  assert.equal(state.manualRefreshing, true);
  assert.deepEqual(requests, ["/api/snapshot?refresh=local", "/api/snapshot?refresh=1&repo_path=%2Frepo"]);
  finishRemote({ok: false, status: 504, json: async () => ({error: "等待远端同步超时"})});
  await refresh;
  assert.equal(state.snapshot.stage, "开发中");
  assert.equal(state.manualRefreshing, false);
  assert.deepEqual(toasts, [["本地已刷新，远端同步失败：等待远端同步超时", "err"]]);

  current.local_only = true;
  requests.length = 0;
  await fetchSnapshot(true);
  assert.deepEqual(requests, ["/api/snapshot?refresh=local"]);
  assert.deepEqual(toasts.at(-1), ["已刷新本地工作树"]);
})().catch(err => { console.error(err); process.exitCode = 1; }).finally(() => clearTimeout(timeout));
"""
        result = subprocess.run(["node", "-"], input=handler + checks, capture_output=True, text=True, timeout=8)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node is required for EventSource lifecycle checks")
    def test_browser_reconnect_does_not_revive_a_closed_or_hidden_subscription(self):
        handlers = BOARD_HTML[BOARD_HTML.index("      function stopStream()"):BOARD_HTML.index("      async function fetchSnapshot(")]
        lifecycle = BOARD_HTML[BOARD_HTML.index('      document.addEventListener("visibilitychange"'):BOARD_HTML.index('      window.addEventListener("pagehide"')]
        harness = r"""
const assert = require("node:assert/strict");
const state = { snapshot: {}, stream: null, receivedSnapshots: 0, lastSnapshotAt: 0, lastHeartbeatAt: 0 };
let now = 100000, badgeWrites = 0;
Date.now = () => now;
const sources = [], timers = new Map(), snapshots = [];
let timerId = 0;
const document = { hidden: false, documentElement: { classList: {toggle() {}} },
  addEventListener(type, cb) { this[type] = cb; } };
function setTimeout(cb) { timers.set(++timerId, cb); return timerId; }
function clearTimeout(id) { timers.delete(id); }
function updateConnectionBadge() { badgeWrites++; }
function updateHeartbeatTime() {}
function updateActivityTimes() {}
function tr(zh) { return zh; }
function applySnapshot(snap) { state.hasLiveSnapshot = true; snapshots.push(snap); return true; }
function renderAll() { renderedRepos = state.snapshot.repos; }
let renderedRepos;
class EventSource {
  static CLOSED = 2;
  constructor(url) { assert.equal(url, "/api/events"); sources.push(this); this.readyState = 1; }
  addEventListener(name, fn) { this[name] = fn; }
  close() { this.readyState = EventSource.CLOSED; }
}
"""
        checks = r"""
connectStream();
connectStream();
assert.equal(sources.length, 1);
const first = sources[0];
first.onopen();
assert.equal(state.streamStatus, "open");
assert.equal(state.receivedSnapshots, 0); // A cached view and an open socket have no receipts.
const progress = {data: JSON.stringify({scan_progress: {done: 1, total: 2}, repos: ["fast"]})};
first["scan-progress"](progress);
assert.deepEqual(renderedRepos, ["fast"]);
assert.deepEqual(state.scanProgress, {done: 1, total: 2});
assert.equal(state.receivedSnapshots, 0);
first.snapshot({data: '{"step":1,"generated_at":2}'});
renderedRepos = null;
first["scan-progress"](progress);
assert.equal(renderedRepos, null);
assert.equal(state.streamStatus, "live");
assert.equal(state.lastSnapshotKind, "initial");
assert.equal(state.receivedSnapshots, 1);
assert.equal(state.lastSnapshotAt, 100);
const writesBeforeHeartbeat = badgeWrites;
now += 10000;
first.heartbeat();
assert.equal(state.lastHeartbeatAt, 110);
assert.equal(state.receivedSnapshots, 1);
assert.equal(state.lastSnapshotAt, 100);
assert.equal(badgeWrites, writesBeforeHeartbeat);
now += 2000;
first.snapshot({data: '{"step":2}'});
assert.equal(state.lastSnapshotKind, "update");
assert.equal(state.lastSnapshotAt, 112);
first["snapshot-error"]({data: '"scan failed"'});
assert.equal(state.receivedSnapshots, 2);
first.readyState = 0; // Native EventSource is already reconnecting.
first.onerror();
assert.equal(state.streamStatus, "reconnecting");
assert.equal(timers.size, 0);
first.onopen();
first.snapshot({data: '{"step":2}'});
assert.equal(state.lastSnapshotKind, "reconnect");
assert.equal(state.receivedSnapshots, 3);
first.readyState = EventSource.CLOSED;
first.onerror();
assert.equal(timers.size, 1);
document.hidden = true;
document.visibilitychange();
assert.equal(timers.size, 0);
now += 5000;
first.snapshot({data: '{"step":9}'});
first.heartbeat();
first.onopen();
assert.equal(state.lastHeartbeatAt, 110);
assert.equal(state.receivedSnapshots, 3);
assert.equal(state.streamStatus, "reconnecting");
state.paused = true;
document.hidden = false;
document.visibilitychange();
assert.equal(sources.length, 1);
state.paused = false;
connectStream();
sources[1].onopen();
sources[1].snapshot({data: '{"step":3}'});
assert.deepEqual(snapshots.map(s => s.step), [1,2,2,3]);
assert.equal(state.lastSnapshotKind, "reconnect");
assert.equal(state.receivedSnapshots, 4);
assert.equal(state.lastSnapshotAt, 117);
"""
        result = subprocess.run(["node", "-"], input=harness + handlers + lifecycle + checks,
                                capture_output=True, text=True, timeout=8)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node is required for board receipt UI checks")
    def test_receipt_display_uses_browser_arrival_time_and_only_flashes_for_snapshots(self):
        display = BOARD_HTML[BOARD_HTML.index("      function updateHeartbeatTime()"):BOARD_HTML.index("      function parseStage(")]
        handlers = BOARD_HTML[BOARD_HTML.index("      function stopStream()"):BOARD_HTML.index("      function handleActionClick(")]
        clock = BOARD_HTML[BOARD_HTML.index("      function formatClock("):BOARD_HTML.index("      function showToast(")]
        harness = r"""
const assert = require("node:assert/strict");
const initial = { generated_at: 123, repos: [], warnings: [] };
const state = { snapshot: initial, receivedSnapshots: 0, lastSnapshotAt: 0, lastHeartbeatAt: 0,
                streamStatus: "connecting", statusPopoverOpen: false };
let now = 1700000000000, reduced = false, flashes = 0, english = false;
Date.now = () => now;
const fields = new Map();
const document = {hidden:false, getElementById(id) {
  if (!fields.has(id)) fields.set(id, {textContent:"", animate() { flashes++; }});
  return fields.get(id);
}};
const field = id => document.getElementById(id).textContent;
function isEn() { return english; }
function tr(zh, en) { return english ? en : zh; }
function prefersReducedMotion() { return reduced; }
function updateActivityTimes() {}
function syncHeaderControls() {}
function showToast() {}
const fetch = async () => ({ok:true, json:async () => initial});
function applySnapshot(snap) { state.snapshot = snap; return !snap.older; }
class EventSource {
  constructor() {}
  addEventListener(type, cb) { this[type] = cb; }
  close() {}
}
"""
        checks = r"""
(async () => {
  connectStream();
  const source = state.stream;
  source.onopen();
  assert.equal(field("connection-label"), "已连接");
  assert.equal(field("snapshot-receipt"), "已收 0 次 · 等待首份数据");
  source.snapshot({data: JSON.stringify(initial)});
  const firstClock = formatClock(now / 1000);
  const firstReceipt = "已收 1 次 · 最近接收 " + firstClock;
  assert.equal(field("snapshot-receipt"), firstReceipt);
  assert.equal(flashes, 1);

  now += 10000;
  source.heartbeat();
  assert.equal(field("snapshot-receipt"), firstReceipt);
  assert.equal(field("heartbeat-at"), ""); // Closed detail has no DOM updates.
  state.statusPopoverOpen = true; updateConnectionBadge(); updateHeartbeatTime();
  assert.equal(field("stream-last"), firstClock + " · 首份快照");
  assert.equal(field("heartbeat-at"), formatClock(now / 1000));
  now += 10000;
  source.heartbeat();
  assert.equal(field("heartbeat-at"), formatClock(now / 1000));
  await fetchSnapshot(true);
  await fetchSnapshot(false);
  updateConnectionBadge();
  assert.equal(field("snapshot-receipt"), firstReceipt);
  assert.equal(flashes, 1);

  reduced = true; english = true;
  now += 1000;
  source.snapshot({data:'{"older":true}'}); // Delivered even if a newer view is already displayed.
  assert.equal(field("snapshot-receipt"), "2 received · Last received " + formatClock(now / 1000));
  assert.equal(field("stream-count"), "2");
  assert.ok(field("stream-last").endsWith(" · Update"));
  assert.equal(flashes, 1);
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        result = subprocess.run(["node", "-"], input=harness + clock + display + handlers + checks,
                                capture_output=True, text=True, timeout=8)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_shared_http_stream_deduplicates_and_recovers(self):
        clock = 100
        stage = "运行中"
        fail = False
        resampled = threading.Event()

        def collect():
            if fail:
                raise ValueError("读取失败\n稍后重试")
            if clock == 101:
                resampled.set()
            snapshot = {
                "summary": {}, "generated_at": clock, "forge_syncing": clock == 101,
                "repos": [{"forge_fetched_at": clock, "last_seen_at": clock}],
                "issues": [{"stage": stage, "pulse": {"idle_seconds": clock, "last_active_ago": str(clock),
                                                      "pulse_summary": str(clock), "activity_state": "warm"}}],
                "forge_connections": {"github": {"last_synced_at": clock, "syncing_repos": int(clock == 101)}},
            }
            return json.dumps(snapshot, ensure_ascii=False).encode()

        sampler = mock.Mock(side_effect=collect)
        feed = BoardEvents(sampler, heartbeat=0.1)
        handler = partial(BoardRequestHandler, cache=ForgeSnapshotCache(), root=None, global_mode=True,
                          local_only=True, version="test", events=feed)
        with LocalHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = "http://127.0.0.1:%d/api/events" % server.server_port
            try:
                with urllib.request.urlopen(url, timeout=4) as first, urllib.request.urlopen(url, timeout=4) as second:
                    self.assertEqual(first.headers.get_content_type(), "text/event-stream")
                    self.assertIsNone(first.headers.get("Content-Length"))
                    self.assertEqual(read_event(first), read_event(second))
                    self.assertEqual(sampler.call_count, 1)
                    clock = 101
                    feed.invalidate()
                    self.assertTrue(resampled.wait(timeout=2))
                    self.assertEqual(read_event(first, include_heartbeat=True), ("heartbeat", {}))
                    self.assertGreaterEqual(sampler.call_count, 2)
                    self.assertEqual(read_event(second, include_heartbeat=True), ("heartbeat", {}))
                    stage = "已通过"
                    feed.invalidate()
                    for client in (first, second):
                        name, snap = read_event(client)
                        self.assertEqual(name, "snapshot")
                        self.assertEqual(snap["issues"][0]["stage"], stage)

                    fail = True
                    feed.invalidate()
                    self.assertEqual(read_event(first), ("snapshot-error", "读取失败\n稍后重试"))
                    fail = False
                    feed.invalidate()
                    self.assertEqual(read_event(first)[0], "snapshot")
                request = urllib.request.Request(url, headers={"Last-Event-ID": "old-session"})
                with urllib.request.urlopen(request, timeout=4) as resumed:
                    self.assertEqual(read_event(resumed)[1]["issues"][0]["stage"], stage)
            finally:
                feed.close()
                server.shutdown()
                thread.join(timeout=2)

    def test_global_first_scan_streams_completed_repos_before_slow_repo(self):
        release = threading.Event()
        collect_repo = monitor.collect_repo_snapshot

        def scan(path, **kwargs):
            if path.name == "slow" and not release.wait(8):
                raise TimeoutError("slow scan was never released")
            return collect_repo(path, **kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = [{"name": name, "path": str(root / name)} for name in ("slow", "missing", "fast")]
            for name in ("slow", "fast"):
                (root / name / "TASK").mkdir(parents=True)
            produce = partial(_board_snapshot, root, True, True, ForgeSnapshotCache())
            feed = BoardEvents(lambda: json.dumps(produce()).encode(),
                               collect_initial=lambda emit: json.dumps(produce(on_progress=emit)).encode())
            handler = partial(BoardRequestHandler, cache=ForgeSnapshotCache(), root=root, global_mode=True,
                              local_only=True, version="test", events=feed)
            with (
                mock.patch.dict(os.environ, {"IDD_CONFIG_DIR": tmp}),
                mock.patch.object(monitor, "load_registered_repos", return_value=records),
                mock.patch.object(monitor, "collect_repo_snapshot", side_effect=scan) as scanner,
                LocalHTTPServer(("127.0.0.1", 0), handler) as server,
            ):
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    url = f"http://127.0.0.1:{server.server_port}/api/events"
                    with urllib.request.urlopen(url, timeout=5) as stream:
                        while True:
                            name, snap = read_event(stream)
                            self.assertEqual(name, "scan-progress")
                            if snap["scan_progress"]["done"] == 2:
                                break
                        self.assertEqual(snap["scan_progress"]["total"], 3)
                        self.assertEqual([r["repo_name"] for r in snap["repos"]], ["fast"])
                        self.assertTrue(any("[missing]" in w for w in snap["warnings"]))
                        release.set()
                        while name == "scan-progress":
                            name, snap = read_event(stream)
                        self.assertEqual(name, "snapshot")
                        self.assertEqual([r["repo_name"] for r in snap["repos"]], ["slow", "fast"])
                        self.assertEqual(snap["summary"]["repo_count"], 2)
                        self.assertTrue(any("[missing]" in w for w in snap["warnings"]))
                        self.assertEqual(scanner.call_count, 3)
                finally:
                    release.set()
                    feed.close()
                    server.shutdown()
                    thread.join()

    def test_last_subscriber_stops_collection_and_resume_reads_fresh(self):
        calls = 0
        sampled = threading.Event()

        def collect():
            nonlocal calls
            calls += 1
            sampled.set()
            return json.dumps({"forge_syncing": False, "summary": {}, "step": calls}).encode()

        feed = BoardEvents(collect, heartbeat=2)
        first = feed.frames()
        self.assertIn(b'"step": 1', next(first))
        first.close()
        sampled.clear()
        feed.invalidate()
        self.assertFalse(sampled.wait(timeout=0.1))
        second = feed.frames()
        self.assertIn(b'"step": 2', next(second))
        second.close()
        feed.close()
        self.assertEqual(list(feed.frames()), [])
        self.assertEqual(calls, 2)

    def test_adaptive_sampling(self):
        for syncing, summary, expected in [
            (True, {}, 1.2), (False, {"coding_now_count": 1}, 4), (False, {"dirty_worktrees": 1}, 4),
            (False, {"active_worktrees": 1}, 8), (False, {}, 15),
        ]:
            with self.subTest(syncing=syncing, summary=summary):
                self.assertEqual(sample_interval({"forge_syncing": syncing, "summary": summary}), expected)

    def test_manual_refresh_joins_pending_remote_scan_and_reports_failure(self):
        cache = ForgeSnapshotCache()
        repo = Path("/repo")
        entered = threading.Event()
        release = threading.Event()

        def fail(*args, **kwargs):
            entered.set()
            release.wait(timeout=3)
            raise ValueError("remote unavailable")

        with (
            mock.patch("monitor.resolve_main_worktree", return_value=repo),
            mock.patch("monitor.has_remote_origin", return_value=True),
            mock.patch.object(cache, "_query_and_store", side_effect=fail) as query,
        ):
            self.assertFalse(cache.refresh_now([repo], timeout=0))
            self.assertTrue(entered.wait(timeout=2))
            # Release the shared in-flight fetch only once the second call joined it.
            schedule = cache._schedule_refresh
            def join(*args):
                task = schedule(*args)
                release.set()
                return task

            with mock.patch.object(cache, "_schedule_refresh", side_effect=join):
                with self.assertRaisesRegex(ValueError, "remote unavailable"):
                    cache.refresh_now([repo], timeout=2)
            self.assertEqual(query.call_count, 1)
