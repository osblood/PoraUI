#!/usr/bin/env python3
"""Fetch the pinned `blood-bindgen` program of Porabuild/blood-bridge, checked by SHA-256, into a folder."""

import io
import platform
import sys
import tarfile
import zipfile
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

URL = "https://github.com/Porabuild/blood-bridge/releases/download/v0.2.0/"
FILES = {
    "Linux": ("blood-bindgen-linux-x64.tar.gz", "d0a75384dba44b5d37719b95350645daea413fdf6a65e0a8428e6d93abaff36e"),
    "Darwin": ("blood-bindgen-macos-arm64.tar.gz", "03f485615bd972e795b675d70f779dcf7ff26a158def518fb0897b33e4f947fe"),
    "Windows": ("blood-bindgen-windows-x64.zip", "ccf396a3cc2908aea8870fea4b2c4e11221ad2d8e9bad4d33589ce73c5ea3484"),
}

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    name, digest = FILES[platform.system()]
    with urlopen(URL + name, timeout=90) as response:
        data = response.read()
    if sha256(data).hexdigest() != digest:
        sys.exit(f"{name} is not the file we know")
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    if name.endswith(".zip"):
        zipfile.ZipFile(io.BytesIO(data)).extractall(out)
    else:
        tarfile.open(fileobj=io.BytesIO(data)).extractall(out, filter="data")
    print(f"{name} verified")
