"""Smoke tests: run the built plugin exe against the mock Elasticsearch server."""
import json
import os
import socket
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_es_server  # noqa: E402

EXE = sys.argv[1] if len(sys.argv) > 1 else os.path.join("dist", "elasticsearch.exe")
REQUIRED_KEYS = ["plugin_version", "heartbeat_required", "units", "Cluster Name", "Cluster status"]


def run(args, label):
    result = subprocess.run([EXE] + args, capture_output=True, text=True, timeout=120)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        print(f"[{label}] output is NOT valid JSON.\n--- stdout ---\n{result.stdout}\n--- stderr ---\n{result.stderr}")
        sys.exit(1)


def dash_args(port):
    """Developer style: --key value"""
    return ["--host", "127.0.0.1", "--port", str(port), "--ssl_option", "false",
            "--elasticsearch_slow_log_enabled", "False"]


def agent_args(port):
    """Site24x7 Windows agent style: key=value"""
    return ["host=127.0.0.1", f"port={port}", "ssl_option=false",
            "elasticsearch_slow_log_enabled=False", "cafile=None"]


def unused_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def check_healthy(data, label, failures):
    if data.get("status") == 0:
        failures.append(f"{label}: returned status 0: {data.get('msg')}")
    for key in REQUIRED_KEYS:
        if key not in data:
            failures.append(f"{label}: missing key '{key}'")
    print(f"{label}: Cluster status = {data.get('Cluster status')}")


def main():
    if not os.path.exists(EXE):
        sys.exit(f"Executable not found: {EXE}")
    failures = []

    server = mock_es_server.start()
    port = server.server_address[1]
    check_healthy(run(dash_args(port), "Test 1"), "Test 1 (--key value)", failures)
    check_healthy(run(agent_args(port), "Test 2"), "Test 2 (agent key=value)", failures)
    server.shutdown()

    data = run(agent_args(unused_port()), "Test 3")
    if data.get("status") != 0 or not data.get("msg"):
        failures.append(f"Test 3 (ES down): expected status 0 + msg, got: {data}")
    print(f"Test 3 (ES down): msg = {data.get('msg')}")

    if failures:
        print("\nFAILED:")
        for f in failures:
            print(" - " + f)
        sys.exit(1)
    print("\nAll smoke tests passed.")


if __name__ == "__main__":
    main()