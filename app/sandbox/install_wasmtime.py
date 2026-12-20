import hashlib
import shutil
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryFile
from urllib.request import urlopen


VERSION = "51.0.0"
ARCHIVES = {
    "amd64": ("x86_64", "a18020674fac4107f329bc9ed720ea9c88e4b30a61e8a527787bcce051123d32"),
    "arm64": ("aarch64", "a263f34aefad1b24ba4d9ca635ddfea415f4acfe3f3f1bb6d4525c34fc6a7397"),
}


def main():
    architecture, digest = ARCHIVES[sys.argv[1]]
    release = f"wasmtime-v{VERSION}-{architecture}-linux"
    url = f"https://github.com/bytecodealliance/wasmtime/releases/download/v{VERSION}/{release}.tar.xz"
    destination = Path("/wasmtime")

    with TemporaryFile() as archive_file:
        with urlopen(url, timeout=30) as response:
            shutil.copyfileobj(response, archive_file)
        archive_file.seek(0)
        if hashlib.file_digest(archive_file, "sha256").hexdigest() != digest:
            raise ValueError(f"Checksum mismatch: {release}")
        archive_file.seek(0)
        with tarfile.open(fileobj=archive_file, mode="r:xz") as archive:
            with archive.extractfile(f"{release}/wasmtime") as binary, destination.open("wb") as output:
                shutil.copyfileobj(binary, output)
    destination.chmod(0o755)


if __name__ == "__main__":
    main()
