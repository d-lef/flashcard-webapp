"""ops/backup.py against a fake PostgREST: paging, file written, old files pruned."""
import http.server
import json
import os
import pathlib
import subprocess
import sys
import threading

ROOT = pathlib.Path(__file__).resolve().parents[1]
ROWS = {"decks": [{"id": "d1", "name": "Hamlet"}],
        "cards": [{"id": f"c{i}", "front": "яд", "back": "poison"} for i in range(2500)],
        "review_stats": [], "irregular_verbs": [{"infinitive": "go"}], "verbs_governance": []}


class Fake(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        table = self.path.split("/rest/v1/")[1].split("?")[0]
        a, b = (int(x) for x in self.headers["Range"].split("-"))
        body = json.dumps(ROWS[table][a:b + 1]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def _env(tmp_path, url):
    return dict(os.environ, FLASHCARDS_SUPABASE_URL=url, FLASHCARDS_SUPABASE_KEY="k",
                HOME=str(tmp_path), USERPROFILE=str(tmp_path), PYTHONIOENCODING="utf-8")


def test_backup(tmp_path):
    srv = http.server.HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    (tmp_path / "flashcards-2000-01-01.json").write_text("{}")
    (tmp_path / "flashcards-2000-01-02.json").write_text("{}")
    r = subprocess.run([sys.executable, str(ROOT / "ops" / "backup.py"), "--out", str(tmp_path), "--keep", "2"],
                       env=_env(tmp_path, f"http://127.0.0.1:{srv.server_port}"), capture_output=True, text=True)
    srv.shutdown()
    assert r.returncode == 0, r.stderr
    files = sorted(tmp_path.glob("flashcards-*.json"))
    assert len(files) == 2 and files[0].name == "flashcards-2000-01-02.json"
    data = json.loads(files[-1].read_text(encoding="utf-8"))
    assert len(data["tables"]["cards"]) == 2500
    assert data["tables"]["decks"][0]["name"] == "Hamlet"


def test_unreachable(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "ops" / "backup.py"), "--out", str(tmp_path)],
                       env=_env(tmp_path, "http://127.0.0.1:9"), capture_output=True, text=True)
    assert r.returncode == 1 and "paused" in r.stderr
    assert not list(tmp_path.glob("flashcards-*.json"))
