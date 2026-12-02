"""Build the bundled Windows app and its per-user installer."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


PROJECT = Path(__file__).resolve().parent.parent


def find_compiler():
    on_path = shutil.which("ISCC.exe")
    if on_path:
        return Path(on_path)
    candidates = [PROJECT / ".build" / "inno" / "ISCC.exe"]
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        if variable in os.environ:
            base = Path(os.environ[variable])
            if variable == "LOCALAPPDATA":
                base /= "Programs"
            candidates.extend(base / f"Inno Setup {version}" / "ISCC.exe" for version in ("7", "6"))
    return next((path for path in candidates if path.is_file()), None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, help="Path to Inno Setup's ISCC.exe")
    parser.add_argument("--version", default="1.1.0")
    args = parser.parse_args()
    compiler = args.compiler.resolve() if args.compiler else find_compiler()
    if compiler is None or not compiler.is_file():
        parser.error("Install Inno Setup or pass the path to ISCC.exe with --compiler.")
    subprocess.run(
        [sys.executable, "-B", "-m", "PyInstaller", "--noconfirm", "--workpath", ".build/pyinstaller",
         "--distpath", ".build/dist", "installer/desktop_companion.spec"],
        cwd=PROJECT, check=True,
    )
    subprocess.run([compiler, f"/DAppVersion={args.version}", "installer/desktop_companion.iss"],
                   cwd=PROJECT, check=True)
    print(PROJECT / "dist" / "DesktopCompanionSetup.exe")


if __name__ == "__main__":
    main()
