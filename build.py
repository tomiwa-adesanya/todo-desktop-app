"""
build.py — Compile the To-Do app into a standalone distributable binary.

Run on the target platform (each OS produces its own binary):

    python build.py

Prerequisites:
    pip install nuitka
    - Windows : Visual Studio Build Tools (C++ workload) or MinGW64
    - macOS   : Xcode Command Line Tools  (xcode-select --install)
    - Linux   : gcc + patchelf            (apt install gcc patchelf)
"""

import platform
import subprocess
import sys

from app import APP_VERSION

APP_NAME = "ToDo"


def build():
    system = platform.system()
    print(f"Building {APP_NAME} v{APP_VERSION} for {system} ...")

    cmd = [
        sys.executable, "-m", "nuitka",

        # -- Output mode ------------------------------------------
        "--standalone",                     # Bundle interpreter + deps.
        "--onefile",                        # Single self-extracting binary.

        # -- Data files -------------------------------------------
        "--include-data-dir=./templates=templates",
        "--include-data-dir=./static=static",

        "--nofollow-import-to=tkinter",

        # -- Binary name + metadata -------------------------------
        f"--output-filename={APP_NAME}",
        f"--product-version={APP_VERSION}",
        f"--product-name={APP_NAME}",
    ]

    # -- Platform-specific flags ----------------------------------

    if system == "Windows":
        # Hide the console window on launch.
        cmd.append("--windows-disable-console")
        # Embed the app icon into the .exe metadata and taskbar.
        cmd.append("--windows-icon-from-ico=static/icons/app.ico")

    elif system == "Darwin":
        # macOS: disable console (takes effect inside .app bundles)
        # and set the app icon.
        cmd.append("--macos-disable-console")
        cmd.append("--macos-app-icon=static/icons/app.ico")

    elif system == "Linux":
        # No console flag needed on Linux (there's no separate
        # console window). Set the icon for desktop entries.
        cmd.append("--linux-icon=static/icons/app.ico")

    # -- Entry point ----------------------------------------------
    cmd.append("app.py")

    print("Running:")
    print("  " + " \\\n    ".join(cmd))
    print()

    result = subprocess.run(cmd)
    if result.returncode == 0:
        ext = ".exe" if system == "Windows" else ""
        print(f"\nBuild succeeded.  Binary: {APP_NAME}{ext}  (v{APP_VERSION})")
    else:
        print(f"\nBuild failed (exit code {result.returncode}).", file=sys.stderr)
        sys.exit(result.returncode)


if __name__ == "__main__":
    build()
