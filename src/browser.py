"""Drive ARGUS.html in headless Chrome, for the tests and the pictures.

    python src/browser.py hologram figures/overview.png   screenshot of the front page
    python src/browser.py aircraft work_folder/jet.png    aircraft view used by demo.py

Set the CHROME environment variable if Chrome is not found.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLACES = [
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]
SCENES = {
    "overview": ("$('homeTab').click()", (1280, 1000)),
    "hologram": ("", (1440, 900)),
    "scan": ("setDepth(1)", (1440, 900)),
    "aircraft": (
        "for (const id of ['intro','caption','diver','instrument','pins']) $(id).style.display='none';"
        "document.querySelector('header').style.display='none';"
        "$('stage').style='height:720px;min-height:0';"
        "measureRoom=()=>{room={far:[0,0],near:[0,0]}};room=null;wake()",
        (1040, 720),
    ),
}
STILL = "--force-prefers-reduced-motion"  # no animation, so every run gives the same page
SOFTWARE_3D = "--enable-unsafe-swiftshader"  # draws the hologram without a graphics card


def chrome():
    """Path to Chrome or Chromium, or None."""
    names = [os.environ.get("CHROME"), "google-chrome", "chromium", "chrome", *PLACES]
    return next((found for n in names if n and (found := shutil.which(n))), None)


def launch(script, *options, page="ARGUS.html", timeout=400):
    """Open the app with extra JavaScript appended, and return what Chrome printed."""
    html = Path(page).read_text(encoding="utf-8")
    head, tail = html.rsplit("</script>", 1)
    # Chrome can hold its profile open for a moment after it exits, hence ignore_cleanup_errors.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        file = Path(folder) / "page.html"
        file.write_text(f"{head}\n{script}\n</script>{tail}", encoding="utf-8")
        command = [chrome(), "--headless", "--disable-gpu", "--no-first-run"]
        command += [f"--user-data-dir={folder}/profile", *options, file.as_uri()]
        done = subprocess.run(command, capture_output=True, timeout=timeout)
    return done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")


def result(script, *options):
    """Run a script that ends by calling report(text), and return that text."""
    script = "const report=t=>{document.body.textContent='REPORT['+t+']END'}\n" + script
    for attempt in range(2):
        dom, stderr = launch(
            script,
            STILL,
            *options,
            "--virtual-time-budget=900000",
            "--timeout=380000",
            "--dump-dom",
        )
        found = re.search(r"<body[^>]*>REPORT\[(.*?)\]END", dom, re.S)
        if found:
            return found[1]
        if "Uncaught" in stderr or attempt:
            raise RuntimeError(
                f"Chrome produced no report on launch {attempt + 1}: {stderr[-800:]}"
            )
    raise RuntimeError("Chrome produced no report")


def screenshot(script, file, size, *options):
    """Save a picture of the page after running a script. Returns the browser log."""
    target = f"--screenshot={Path(file).resolve()}"
    window = f"--window-size={size[0]},{size[1]}"
    wait = "--virtual-time-budget=9000"
    log = "--enable-logging=stderr"
    flags = [target, window, wait, log, STILL, SOFTWARE_3D, "--hide-scrollbars"]
    return launch(script, *flags, *options)[1]


if __name__ == "__main__":
    screenshot(SCENES[sys.argv[1]][0], sys.argv[2], SCENES[sys.argv[1]][1])
