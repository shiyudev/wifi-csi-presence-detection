"""live_bridge.py — 把采集 jsonl 按实时节奏推送给 CSI-occupancy-ui 的「实时监控」。

契约（对应 UI 的 assets/live.js，逐字段对齐）：
    GET /events  →  text/event-stream（带 CORS，页面可从任意端口订阅）
    data: {"type":"hello","source":"..."}                    握手，说明数据来源
    data: {"type":"frames","ts":[秒,...],"amp":[[64振幅],...]} 批量帧
    新订阅者加入 → 流回到起点重播（时间戳回绕，live.js 会自动清缓冲重新切窗）

用法:
    python live_bridge.py <file.jsonl> [--port 9010] [--speed 1.0] [--once]

    --speed 2.0 两倍速播放；默认 --loop 循环播放，--once 播完即停。
    帧率由数据自身时间戳决定（~100 Hz），窗口切分与推理全部在浏览器完成。
"""

import argparse
import json
import math
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BATCH_S = 0.05   # 每批最多覆盖的真实时间（秒）；批内帧按时间戳自然分布
QLEN = 4000      # 每个订阅者的缓冲上限


class Hub:
    """一条共享流：后台线程推进流位置，多个 SSE 订阅者排队收增量。"""

    def __init__(self, frames, source_name):
        self.frames = frames          # [(t, amp), ...]，t 为相对首帧的秒数
        self.source_name = source_name
        self.subs = []
        self.pos = 0
        self.lock = threading.Lock()
        self.running = True

    def add(self, q):
        with self.lock:
            self.subs.append(q)
            self.pos = 0              # 新订阅者 → 回到流起点，全体重新同步

    def remove(self, q):
        with self.lock:
            if q in self.subs:
                self.subs.remove(q)

    def loop(self, speed, once):
        wall0 = time.monotonic()             # 流起点对应的墙钟基准
        while self.running:
            with self.lock:
                pos = self.pos
                subs = list(self.subs)
                if pos == 0:
                    wall0 = time.monotonic()  # 流(重)起点 → 重置墙钟，避免漂移
            if pos >= len(self.frames):
                if once:
                    self.running = False
                    break
                with self.lock:
                    self.pos = 0
                wall0 = time.monotonic()
                continue
            # 本批覆盖 data-BATCH_S·speed 秒的数据帧，批间按墙钟对齐，保持真实节奏
            t0 = self.frames[pos][0]
            budget = BATCH_S * max(speed, 0.05)
            ts, amps, i = [], [], pos
            while i < len(self.frames):
                t, amp = self.frames[i]
                if t - t0 > budget:
                    break
                ts.append(t)
                amps.append(amp)
                i += 1
            if not ts:
                time.sleep(0.01)
                continue
            payload = json.dumps({"type": "frames", "ts": ts, "amp": amps})
            with self.lock:
                self.pos = i
            for q in subs:
                try:
                    q.put_nowait(payload)
                except queue.Full:
                    pass                      # 慢订阅者丢弃增量，保实时性
            # 与墙钟对齐：本批末尾的 data 时间 → 对应真实时间，睡掉差值
            sleep_s = wall0 + ts[-1] / speed - time.monotonic()
            if sleep_s > 0:
                time.sleep(sleep_s)


class Handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):                     # CORS 预检兜底
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.end_headers()

    def do_GET(self):
        if self.path.split("?", 1)[0] != "/events":
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        q = queue.Queue(QLEN)
        hub.add(q)
        try:
            self.wfile.write(b"data: " + json.dumps(
                {"type": "hello", "source": hub.source_name}).encode("utf-8") + b"\n\n")
            self.wfile.flush()
            while True:
                try:
                    payload = q.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")   # 注释行，保活
                    self.wfile.flush()
                    continue
                self.wfile.write(b"data: " + payload.encode("utf-8") + b"\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            hub.remove(q)

    def log_message(self, *args):
        pass


def load_jsonl(path):
    """解析采集文件：csi 帧 → [(相对秒, 64 维振幅)]。字段口径与 UI replay.js 一致。"""
    frames, meta = [], {}
    t0 = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                continue
            if o.get("type") == "metadata":
                meta = o
            elif o.get("type") == "csi" and o.get("i") and o.get("q"):
                us = o.get("device_capture_us")
                if us is None:
                    continue
                if t0 is None:
                    t0 = int(us)
                t = (int(us) - t0) / 1e6
                n = min(len(o["i"]), len(o["q"]))
                amp = [math.sqrt(o["i"][c] ** 2 + o["q"][c] ** 2) for c in range(n)]
                if len(amp) == 64:
                    frames.append((t, amp))
    return frames, meta


def main():
    ap = argparse.ArgumentParser(description="CSI jsonl → SSE 实时桥")
    ap.add_argument("file", help="采集 jsonl 路径")
    ap.add_argument("--port", type=int, default=9010)
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--once", action="store_true", help="播完即停，不循环")
    args = ap.parse_args()

    frames, meta = load_jsonl(args.file)
    if not frames:
        print("[live_bridge] 未解析到 csi 帧，请检查文件")
        return
    action = meta.get("action") or args.file
    room = meta.get("room", "")
    source = "live_bridge · %s · %s（%d 帧 %.1fs）" % (
        action, room, len(frames), frames[-1][0])
    print("[live_bridge] %s" % source)
    print("[live_bridge] 监听 http://127.0.0.1:%d/events （Ctrl+C 退出）" % args.port)

    global hub
    hub = Hub(frames, source)
    threading.Thread(target=hub.loop, args=(args.speed, args.once), daemon=True).start()

    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        hub.running = False


if __name__ == "__main__":
    main()
