"""大脑的 8000 端口默认只许本机访问。

/mcp 没有鉴权，锁在前面的 Caddy 上。2027-01-01 实测：从非本机地址不带任何口令
就能列出并调用全部记忆工具。这里真的把 server.py 跑起来敲门，不靠读源码。
"""
import json
import os
import pathlib
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


def _lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))      # 不发包，只问路由用哪个本机地址
        return s.getsockname()[0]
    finally:
        s.close()


def _reachable(ip):
    try:
        with socket.create_connection((ip, 8000), timeout=2):
            return True
    except OSError:
        return False


@pytest.fixture
def start(tmp_path):
    if _reachable("127.0.0.1"):
        pytest.fail("8000 已被占用，这条测试测不了（先停掉本机的大脑）")
    procs = []

    def _go(**extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith("OMBRE_")}
        env.update(OMBRE_TRANSPORT="streamable-http", OMBRE_BUCKETS_DIR=str(tmp_path),
                   PYTHONDONTWRITEBYTECODE="1", **extra)
        p = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env, cwd=tmp_path,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        procs.append(p)
        for _ in range(150):
            if _reachable("127.0.0.1"):
                return
            assert p.poll() is None, "server.py 起不来"
            time.sleep(0.2)
        pytest.fail("30 秒没起来")
    yield _go
    for p in procs:
        p.terminate()
        p.wait(10)


def _mcp_init(host_header):
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-03-26", "capabilities": {},
        "clientInfo": {"name": "t", "version": "1"}}}
    req = urllib.request.Request("http://127.0.0.1:8000/mcp", json.dumps(body).encode(), {
        "Content-Type": "application/json", "Host": host_header,
        "Accept": "application/json, text/event-stream"})
    return _open(req, timeout=10).status


def test_default_is_local_only_and_proxy_still_gets_in(start):
    start()
    assert not _reachable(_lan_ip()), "8000 还在对外开着——没口令就能删她的记忆"
    # Caddy 从本机转进来、Host 头是公网域名：Claude App 走的就是这条，不能被拒
    assert _mcp_init("ombre-host.example.ts.net") == 200
    assert _mcp_init("127.0.0.1:8000") == 200


def test_container_can_opt_in_to_all_interfaces(start):
    start(OMBRE_HOST="0.0.0.0")
    assert _reachable(_lan_ip())
    assert "ENV OMBRE_HOST=0.0.0.0" in (ROOT / "Dockerfile").read_text(encoding="utf-8")
