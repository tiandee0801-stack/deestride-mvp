"""Idea to Launch Kit hook for an isolated identity and dossier restart check."""

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from secrets import token_hex
from urllib.error import URLError
from urllib.request import Request, urlopen


def request(port, path, data=None, method="GET", token=None):
    headers = {"Content-Type": "application/json"} if data is not None else {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = Request(
        f"http://127.0.0.1:{port}{path}",
        data=None if data is None else json.dumps(data).encode(),
        headers=headers,
        method=method,
    )
    with urlopen(req, timeout=3) as response:
        return json.load(response)


def write_state(path, data):
    temporary = path.with_suffix(".tmp")
    file_descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(file_descriptor, "w") as stream:
        json.dump(data, stream)
    temporary.replace(path)


def start(folder):
    env = dict(
        os.environ,
        APP_ENV="test",
        DATABASE_URL=f"sqlite:///{folder / 'stage-2-1.db'}",
        LLM_PROVIDER="template",
        MODEL_API_KEY="",
        PYTHONDONTWRITEBYTECODE="1",
    )
    env.pop("DEEPSEEK_API_KEY", None)
    with (folder / "server.log").open("ab") as log:
        subprocess.run(
            [sys.executable, "-m", "backend.scripts.init_db"],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
        with socket.socket() as bind_socket:
            bind_socket.bind(("127.0.0.1", 0))
            port = bind_socket.getsockname()[1]
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(port)],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    try:
        for _ in range(80):
            if server.poll() is not None:
                raise RuntimeError("Restart check service exited")
            try:
                if request(port, "/health")["status"] == "ok":
                    write_state(folder / "server.json", {"port": port, "pid": server.pid})
                    print(server.pid)
                    return
            except (URLError, TimeoutError):
                time.sleep(0.15)
        raise RuntimeError("Restart check service did not become ready")
    except BaseException:
        if server.poll() is None:
            server.terminate()
        raise


def write_and_read(folder, port, action, value):
    if value is None:
        raise SystemExit("The verifier must provide its marker or record ID.")
    if action == "write":
        payload = request(
            port,
            "/api/users/register",
            {"nickname": f"restart-{token_hex(6)}", "password": token_hex(20), "session_transport": "bearer"},
            "POST",
        )
        token = payload["token"]
        account_id = payload["user"]["id"]
        request(
            port, "/api/camps/me/screening",
            {"training_clearance": True, "goal": value}, "PUT", token,
        )
        write_state(folder / "learner.json", {"id": account_id, "token": token})
        print(account_id)
    else:
        learner = json.loads((folder / "learner.json").read_text())
        if str(learner["id"]) != value:
            raise SystemExit("Record ID differs from the isolated learner.")
        snapshot = request(port, "/api/camps/me", token=learner["token"])
        if snapshot["learner_id"] != learner["id"]:
            raise SystemExit("Authenticated learner differs after restart.")
        print(snapshot["dossier"]["goal"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "write", "read", "stop"))
    parser.add_argument("value", nargs="?")
    args = parser.parse_args()
    raw_folder = os.environ.get("RESTART_CHECK_DIR")
    if not raw_folder or not Path(raw_folder).is_dir():
        raise SystemExit("A dedicated RESTART_CHECK_DIR is required.")
    folder = Path(raw_folder).resolve()
    if args.action == "start":
        start(folder)
        return
    state = folder / "server.json"
    if args.action == "stop" and not state.exists():
        return
    server = json.loads(state.read_text())
    if args.action == "stop":
        try:
            os.kill(server["pid"], signal.SIGTERM)
        except ProcessLookupError:
            pass
    else:
        write_and_read(folder, server["port"], args.action, args.value)


if __name__ == "__main__":
    main()
