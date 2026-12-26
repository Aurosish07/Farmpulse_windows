"""Build the sidecar with the platform's native Python 3.12 interpreter."""
import os
from pathlib import Path
import subprocess
import sys

stage = Path(__file__).resolve().parents[1] / "stage"
source = stage / "backend"
env = dict(os.environ, FARM_HOME=str(stage / "scratch"), FARM_SECRET="packaging-only",
           DJANGO_SETTINGS_MODULE="settings", PYTHONPATH=str(source))
args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--noupx",
        "--name", "api", "--distpath", str(stage), "--workpath", str(stage / "freeze"),
        "--specpath", str(stage), "--paths", str(source), "--add-data", f"{source / 'setup.html'}:.",
        "--hidden-import", "urls", "--hidden-import", "settings", "--hidden-import", "desktop_urls",
        "--hidden-import", "django.db.backends.sqlite3.base",
        "--collect-all", "rest_framework", "--collect-all", "rest_framework_simplejwt",
        "--collect-all", "corsheaders"]
for path in source.glob("*/__init__.py"):
    if path.parent.name != "__pycache__":
        args.extend(["--collect-submodules", path.parent.name])
subprocess.run([*args, str(source / "launch.py")], cwd=source, env=env, check=True)
suffix = ".exe" if os.name == "nt" else ""
(stage / "api" / ("api" + suffix)).replace(stage / "api" / ("farm-api" + suffix))
