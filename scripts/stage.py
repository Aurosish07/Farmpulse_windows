"""Materialize pinned, tracked sources in ignored staging directories only."""
import ast
import io
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "stage"
PINS = {"backend": "7d7b36377a7f7da056c987fb7a24eb292f142a77",
        "frontend": "d0e7a2253211954433e28517e35c303f270376b7"}


def export(kind, target):
    repo = ROOT / ".private" / kind
    raw = subprocess.check_output(["git", "-C", repo, "archive", PINS[kind]])
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for item in archive:
            path = Path(item.name)
            if not item.isfile() or path.name.startswith("."):
                continue
            if kind == "backend" and path.suffix != ".py":
                continue
            if kind == "frontend" and path.parts[0] not in {
                "public", "src", "utils", "tsconfig.json", "postcss.config.mjs",
                "package.json", "package-lock.json"
            }:
                continue
            archive.extract(item, target, filter="data")


class LocalUploads(ast.NodeTransformer):
    """Convert storage operations in pinned builds, without vendoring cloud SDKs."""
    def visit_Import(self, node):
        if node.names[0].name == "boto3":
            return ast.parse("import desktop_media").body[0]
        return node

    def visit_Assign(self, node):
        name = ast.unparse(node.targets[0])
        if name.startswith("AWS_") or name == "s3":
            return None
        if "amazonaws.com" in ast.unparse(node.value):
            if isinstance(node.value, ast.Subscript):
                node.value = node.value.value.func.value
            else:
                node.value = ast.Name(id="saved_url", ctx=ast.Load())
        return node

    def visit_Return(self, node):
        if "amazonaws.com" in ast.unparse(node):
            return ast.parse("return saved_url").body[0]
        return node

    def visit_Expr(self, node):
        call = node.value
        if isinstance(call, ast.Call):
            method = ast.unparse(call.func)
            if method == "s3.upload_fileobj":
                source = ast.unparse(call.args[0])
                return ast.parse(f"saved_url = desktop_media.save({source})").body[0]
            if method == "s3.delete_object":
                key = next(k.value for k in call.keywords if k.arg == "Key")
                return ast.parse(f"desktop_media.discard({ast.unparse(key)})").body[0]
            if method == "print" and "uploading to S3" in ast.unparse(call):
                return ast.Raise()
        return node


def backend():
    dest = STAGE / "backend"
    if dest.exists():
        shutil.rmtree(dest)
    export("backend", dest)
    shutil.copytree(ROOT / "runtime", dest, dirs_exist_ok=True)
    settings = dest / "settings.py"
    source = settings.read_text(encoding="utf8")
    source = re.sub(r"(?m)^SECRET_KEY = .*", "SECRET_KEY = os.environ['FARM_SECRET']", source)
    source = re.sub(r"(?m)^load_dotenv.*|^.*django.contrib.postgres.*", "", source)
    settings.write_text(source + "\nfrom desktop_settings import *\n", encoding="utf8")
    users = dest / "users/views.py"
    auth = users.read_text(encoding="utf8").replace("@permission_classes([AllowAny])",
                                                   "@permission_classes([IsAuthenticated])")
    auth = auth.replace("class LoginView(APIView):", "class LoginView(APIView):\n    permission_classes = [AllowAny]")
    users.write_text(auth, encoding="utf8")
    for module in ("farms", "transactions", "activity", "dailylog"):
        path = dest / module / "views.py"
        tree = LocalUploads().visit(ast.parse(path.read_text(encoding="utf8")))
        code = ast.unparse(ast.fix_missing_locations(tree))
        if "desktop_media.save(" not in code or any(x in code for x in ("amazonaws", "boto3", "AWS_")):
            raise RuntimeError(f"Storage transformation failed in {module}")
        path.write_text(code + "\n", encoding="utf8")
    for module in ("transactions", "dailylog"):
        path = dest / module / "models.py"
        path.write_text(path.read_text(encoding="utf8")
                        .replace("models.URLField(blank=", "models.CharField(max_length=500, blank=")
                        .replace("models.URLField(", "models.CharField(")
                        .replace("return self.file.name", "return self.file or ''"), encoding="utf8")


def frontend():
    web = STAGE / "web"
    if web.exists():
        shutil.rmtree(web)
    export("frontend", web)
    (web / "next.config.mjs").write_text(
        'export default {output:"standalone", outputFileTracingRoot:process.cwd(), images:{unoptimized:true}, '
        'poweredByHeader:false, experimental:{cpus:2}};\n')
    path = web / "src/pages/dashboard.tsx"
    lines = path.read_text(encoding="utf8").splitlines(keepends=True)
    # Pinned revision. Remove the network effect and show the saved location.
    if "open-meteo.com" not in lines[109] or "Weather data" not in lines[319]:
        raise RuntimeError("Review dashboard integration")
    lines[319] = '<p className="font-semibold text-emerald-900">Offline mode</p>\n'
    lines[321] = '{selectedFarm?.location || "Saved on this computer"}\n'
    del lines[100:149]
    path.write_text("".join(lines), encoding="utf8")


if __name__ == "__main__":
    backend()
    frontend()
