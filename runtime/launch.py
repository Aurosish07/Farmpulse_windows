"""Private Waitress instance. The parent owns stdin and supplies a fresh capability."""
import os
from pathlib import Path
import secrets
import sys
import threading

from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from waitress import create_server
from snapshot import backup


def main():
    token = sys.stdin.readline().strip()
    if len(token) != 64:
        raise RuntimeError("Start through FarmPulses")
    home = Path(os.environ["FARM_HOME"])
    home.mkdir(parents=True, exist_ok=True)
    backup(home)
    secret = home / "secret"
    if not secret.exists():
        with secret.open("x") as stream:
            stream.write(secrets.token_urlsafe(64))
    os.environ["FARM_SECRET"] = secret.read_text().strip()
    os.environ["DJANGO_SETTINGS_MODULE"] = "settings"
    app = get_wsgi_application()
    call_command("migrate", interactive=False, verbosity=0)

    def gated(environ, start):
        supplied = environ.pop("HTTP_X_FARM_SESSION", "")
        if not secrets.compare_digest(supplied.encode(), token.encode()):
            start("403 Forbidden", [("Content-Length", "0")])
            return [b""]
        return app(environ, start)

    server = create_server(gated, host="127.0.0.1", port=0, threads=3,
                           max_request_body_size=64 * 1024 * 1024)
    print(f"READY {server.effective_port}", flush=True)

    def monitor():
        sys.stdin.read()
        server.task_dispatcher.shutdown(cancel_pending=False, timeout=10)
        os._exit(0)

    threading.Thread(target=monitor, daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
