"""Prepare the standalone Next server, including assets omitted by standalone output."""
from pathlib import Path
import shutil

stage = Path(__file__).resolve().parents[1] / "stage"
web = stage / "web"
site = stage / "site"
standalone = web / ".next/standalone"
if not (standalone / "server.js").exists():
    standalone = standalone / "stage/web"
if not (standalone / "server.js").is_file():
    raise RuntimeError("Run the production frontend build first")
if site.exists():
    shutil.rmtree(site)
shutil.copytree(standalone, site)
if standalone.parent.name == "stage":
    shutil.copytree(standalone.parents[1] / "node_modules", site / "node_modules", dirs_exist_ok=True)
shutil.copytree(web / "public", site / "public", dirs_exist_ok=True)
shutil.copytree(web / ".next/static", site / ".next/static", dirs_exist_ok=True)
server = site / "server.js"
code = server.read_text(encoding="utf8")
if "port: currentPort," not in code or "}).catch((err)" not in code:
    raise RuntimeError("Review Next standalone startup contract")
code = code.replace("port: currentPort,", "port: 0,").replace(
    "}).catch((err)", """}).then(() => {
  console.log('READY ' + process.env.PORT)
  process.stdin.on('end', () => process.exit(0))
  process.stdin.resume()
}).catch((err)""")
server.write_text(code, encoding="utf8")
