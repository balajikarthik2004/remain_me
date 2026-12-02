from pathlib import Path
import sys

from PyInstaller.utils.hooks import copy_metadata

project = Path(SPECPATH).resolve().parent
assets = project / "assets"
datas = [
    (str(assets / "shadow_soldiers"), "assets/shadow_soldiers"),
    (str(assets / "app_icon.png"), "assets"),
    (str(assets / "app_icon.ico"), "assets"),
]
for package in ("Pillow", "pystray", "six"):
    datas += copy_metadata(package)
python_license = Path(sys.base_prefix) / "LICENSE.txt"
if python_license.is_file():
    datas.append((str(python_license), "licenses/python"))

analysis = Analysis(
    [str(project / "desktop_companion.pyw")],
    pathex=[str(project)],
    datas=datas,
    hiddenimports=["desktop_puppy", "pystray._win32"],
    excludes=["numpy"],
)
archive = PYZ(analysis.pure)
exe = EXE(
    archive, analysis.scripts, [],
    exclude_binaries=True,
    name="Desktop Companion",
    console=False,
    upx=False,
    icon=str(assets / "app_icon.ico"),
)
bundle = COLLECT(exe, analysis.binaries, analysis.datas, upx=False, name="Desktop Companion")
