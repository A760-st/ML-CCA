"""Install project dependencies with exactly one, headless OpenCV wheel.

Ultralytics declares the GUI-enabled opencv-python package even for server use.
The project uses no OpenCV GUI APIs, so this installer replaces that transitive
wheel with opencv-python-headless after installing all other declared deps.
"""
from __future__ import annotations

import subprocess
import sys


def run(*args: str) -> None:
    subprocess.run([sys.executable, "-m", "pip", *args], check=True)


def main() -> None:
    run("install", "-r", "requirements.txt")
    # Uninstall all OpenCV variants so shared cv2 files cannot be left from the
    # GUI package, then reinstall only the project's declared headless wheel.
    run("uninstall", "-y", "opencv-python", "opencv-contrib-python",
        "opencv-contrib-python-headless")
    run("install", "--force-reinstall", "--no-deps",
        "opencv-python-headless>=4.9,<5")

    from importlib.metadata import distributions

    installed = sorted(
        (dist.metadata.get("Name", "").lower(), dist.version)
        for dist in distributions()
        if dist.metadata.get("Name", "").lower() in {
            "opencv-python", "opencv-python-headless",
            "opencv-contrib-python", "opencv-contrib-python-headless",
        }
    )
    if len(installed) != 1 or installed[0][0] != "opencv-python-headless":
        raise RuntimeError(f"Expected only opencv-python-headless; found {installed!r}")
    import cv2

    if not getattr(cv2, "__version__", None):
        raise RuntimeError("The installed cv2 module did not initialize correctly.")
    build = cv2.getBuildInformation()
    gui_line = next((line.strip() for line in build.splitlines()
                     if line.strip().startswith("GUI:")), "")
    if gui_line and not gui_line.endswith("NONE"):
        raise RuntimeError(f"Expected a headless OpenCV build; found {gui_line!r}")
    print(f"Verified {installed[0][0]} {installed[0][1]} ({cv2.__version__})")
    print("OpenCV GUI support:", gui_line or "not reported")


if __name__ == "__main__":
    main()
