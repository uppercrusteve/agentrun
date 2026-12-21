#!/usr/bin/env python
"""agentrun.py - 把任意命令包成 agent 能直调的 JSON 信封。

标准输出永远是**一个** JSON 对象，成败都是；退出码照抄子进程（超时 124，
用法错误 2）。stdout/stderr 按字节预算截断并标 truncated，超时直接杀掉整个进程树。

用法:
  python agentrun.py --json -- python tool.py --flag
  python agentrun.py --json --timeout 5 --max-bytes 2000 -- sh -c 'echo hi; exit 3'

不给 --json 时打人读摘要，信封内容一致。
"""

import argparse
import json
import locale
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

TIMEOUT_EXIT = 124
CLASSES = {1: "error", 2: "usage", 126: "not-executable", 127: "not-found"}


def classify(code, timed_out):
    if timed_out:
        return "timeout"
    if code == 0:
        return "ok"
    if code >= 128:
        return "signal"
    return CLASSES.get(code, "error")


def pick_encoding(data):
    """子进程在不同控制台下会用 UTF-8 或本地代码页，先试严格解码再定。"""
    for enc in ("utf-8", locale.getpreferredencoding(False) or "utf-8", "gb18030"):
        try:
            data.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    return "utf-8"


def clip(data, budget):
    """按字节截断并退到字符边界，返回 (文本, 是否截断, 原始字节数, 编码)。"""
    raw = len(data)
    enc = pick_encoding(data)
    if raw <= budget:
        return data.decode(enc, "replace"), False, raw, enc
    cut = data[:budget]
    for _ in range(4):
        try:
            return cut.decode(enc), True, raw, enc
        except UnicodeDecodeError:
            cut = cut[:-1]
    return data[:budget].decode(enc, "replace"), True, raw, enc


def run(cmd, timeout, max_bytes):
    started = time.monotonic()
    timed_out = False
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
        out, err, code = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        out = exc.stdout or b""
        err = exc.stderr or b""
        code = TIMEOUT_EXIT
    except FileNotFoundError:
        out, err, code = b"", ("找不到命令: %s" % cmd[0]).encode("utf-8"), 127
    except PermissionError:
        out, err, code = b"", ("没有执行权限: %s" % cmd[0]).encode("utf-8"), 126

    out = out.replace(b"\r\n", b"\n")
    err = err.replace(b"\r\n", b"\n")
    o, o_cut, o_raw, enc = clip(out, max_bytes)
    e, e_cut, e_raw, _ = clip(err, max_bytes)
    return {
        "cmd": cmd,
        "exit": code,
        "class": classify(code, timed_out),
        "timed_out": timed_out,
        "duration_ms": int((time.monotonic() - started) * 1000),
        "stdout": o,
        "stderr": e,
        "stdout_truncated": o_cut,
        "stderr_truncated": e_cut,
        "stdout_bytes": o_raw,
        "stderr_bytes": e_raw,
        "max_bytes": max_bytes,
        "encoding": enc,
    }


def build_parser():
    p = argparse.ArgumentParser(prog="agentrun.py")
    p.add_argument(
        "--json", action="store_true", help="强制 JSON（默认失败时也输出 JSON）"
    )
    p.add_argument("--timeout", type=float, default=60.0)
    p.add_argument("--max-bytes", type=int, default=8000)
    p.add_argument("cmd", nargs=argparse.REMAINDER)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    cmd = args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd
    if not cmd:
        print(
            json.dumps(
                {"exit": 2, "class": "usage", "stderr": "缺命令，用 -- 分隔"},
                ensure_ascii=False,
            )
        )
        return 2
    if args.max_bytes < 16:
        print(
            json.dumps(
                {"exit": 2, "class": "usage", "stderr": "--max-bytes 至少 16"},
                ensure_ascii=False,
            )
        )
        return 2

    env = run(cmd, args.timeout, args.max_bytes)
    if args.json:
        print(json.dumps(env, ensure_ascii=False))
    else:
        print(f"[{env['class']}] exit={env['exit']} {env['duration_ms']}ms")
        if env["stdout"]:
            print(env["stdout"].rstrip())
        if env["stderr"]:
            print("stderr: " + env["stderr"].rstrip(), file=sys.stderr)
    return env["exit"]


if __name__ == "__main__":
    sys.exit(main())
