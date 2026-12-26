"""Exercise the real server twice with an isolated Windows-like data path."""
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import requests

ROOT = Path(__file__).resolve().parents[1]
command = sys.argv[1:] or [sys.executable, str(ROOT / "stage/backend/launch.py")]


@contextmanager
def server(home):
    token = secrets.token_hex(32)
    proc = subprocess.Popen(command, env=dict(os.environ, FARM_HOME=str(home)),
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        proc.stdin.write(token + "\n")
        proc.stdin.flush()
        line = proc.stdout.readline()
        assert line.startswith("READY "), line
        base = f"http://127.0.0.1:{int(line.split()[1])}"
        client = requests.Session()
        client.trust_env = False
        assert client.get(base + "/desktop/status/", timeout=5).status_code == 403
        client.headers["X-Farm-Session"] = token

        def call(path, expected=200, **kwargs):
            method = "POST" if "data" in kwargs or "files" in kwargs or "json" in kwargs else "GET"
            response = client.request(method, base + path, timeout=20, allow_redirects=False, **kwargs)
            assert response.status_code == expected, (path, response.status_code, response.text[:400])
            return response
        yield call
    finally:
        proc.stdin.close()
        try:
            assert proc.wait(timeout=15) == 0
        except subprocess.TimeoutExpired:
            proc.kill()
            raise


with tempfile.TemporaryDirectory(prefix="Farm test ") as directory:
    home = Path(directory)
    password = secrets.token_urlsafe(18)
    login = dict(email="test@example.org", password=password)
    data = dict(**login, confirm=password, farm="Test Orchard", name="Sam", phone="9123456780")
    with server(home) as call:
        assert call("/desktop/status/").json()["setup"]
        assert "must match" in call("/desktop/setup/", data={**data, "confirm": "different"}).text
        call("/desktop/setup/", 302, data=data)
        assert not call("/desktop/status/").json()["setup"]
        call("/desktop/setup/", 302, data=data)
        auth = call("/api/login/", json=login).json()
        headers = {"Authorization": "Bearer " + auth["access"]}
        # GET calls with explicit headers
        def get(path):
            return call(path, headers=headers)
        farms = get("/api/farms/").json()["farms"]
        assert len(farms) == 1 and farms[0]["name"] == data["farm"]
        pk = farms[0]["id"]
        base = f"/api/farms/{pk}/"
        call(base + "inventory/", 401)
        day = "2026-04-21"
        item = call(base + "inventory/", 201, headers=headers, json={
            "name": "Seeds", "sku_id": "test-one", "date_acquired": day,
            "quantity": "12.345", "inventory_type": "consumable"
        }).json()
        assert item["quantity"] == "12.345"
        for kind, amount in [("income", "10.10"), ("income", "0.20"), ("expense", "3.05")]:
            receipt = call(base + "transactions/", 201, headers=headers,
                           data={"type": kind, "date": day, "category": "Test",
                                 kind + "_item": "Seed", "amount": amount},
                           files={"attachment_file": ("receipt.pdf", b"receipt")}).json()
            assert get(receipt["attachment"]).content == b"receipt"
        assert get(base + "transactions/stats/").json()["net_profit"] == 7.25
        log = call(base + "dailylogs/", 201, headers=headers, data={"date": day},
                   files={"attachment_files": ("log.txt", b"daily log")}).json()
        assert get(log["attachments"][0]["file"]).content == b"daily log"
        activity = call("/api/activities/", 201, headers=headers,
                        data={"date": day, "farm": pk, "activity_type": "Watering"},
                        files={"picture": ("field.png", b"field")}).json()
        assert get(activity["picture"]).content == b"field"
        get(f"/api/api/dashboard/{pk}/")
        def upload():
            return call(f"/api/farms/{pk}/images/", 201, headers=headers,
                        files={"image": ("photo.jpg", b"example", "image/jpeg")}).json()["image"]
        url = upload()
        assert url.startswith("/media/uploads/") and upload() != url
        assert get(url).content == b"example"
    with server(home) as call:
        assert not call("/desktop/status/").json()["setup"]
        assert call(url).content == b"example"
        assert call("/api/login/", json=login).json()["role"] == "admin"
    with ZipFile(next((home / "backups").glob("*.zip"))) as archive:
        assert archive.read(url.lstrip("/")) == b"example"
        assert "farm.sqlite3" in archive.namelist()
    print("PASS: access gate, setup, JWT, farms, stock, financial totals, dashboard, four upload paths, restart, backup")
