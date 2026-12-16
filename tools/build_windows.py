"""Build and validate the Windows EXE and distribution ZIP."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile


NAME = "AssetsUploader"
MANUAL = "설치안내.txt"


def build_environment(work):
    environment = os.environ.copy()
    environment["PYINSTALLER_CONFIG_DIR"] = str(work / "pyinstaller-cache")
    libraries = Path(sys.base_prefix) / "tcl"
    for prefix, variable, entry in (("tcl", "TCL_LIBRARY", "init.tcl"), ("tk", "TK_LIBRARY", "tk.tcl")):
        archives = sorted(libraries.glob(f"lib{prefix}9*.zip"))
        if archives:
            output = work / "tcl-tk"
            with ZipFile(archives[-1]) as archive:
                archive.extractall(output)
            library = output / f"{prefix}_library"
            if not (library / entry).is_file():
                raise RuntimeError(f"{entry} is missing from {archives[-1].name}.")
            environment[variable] = str(library)
    return environment


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_checksum(path):
    report = path.with_suffix(path.suffix + ".sha256")
    report.write_text(f"{checksum(path)}  {path.name}\n", encoding="ascii")
    return report


def publish_copy(source, target):
    # Create the file in the release directory so Windows inherits its permissions.
    # Moving directly from TemporaryDirectory would keep the private staging ACL.
    temporary = target.with_name(f".{target.name}.{uuid4().hex}.tmp")
    output = temporary.open("xb")
    try:
        with output, source.open("rb") as original:
            shutil.copyfileobj(original, output)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    if os.name != "nt":
        raise SystemExit("Build this distribution with Windows Python.")
    root = Path(__file__).resolve().parents[1]
    build_dir = root / "build" / "packaging"
    build_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="package-", dir=build_dir) as location:
        work = Path(location)
        package = work / NAME
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--onefile", "--console", "--noupx",
            "--hide-console", "hide-early", "--noconfirm", "--name", NAME,
            "--paths", str(root), "--workpath", str(work / "work"), "--specpath", str(work),
            "--distpath", str(package), str(root / "tools" / "app_entry.py"),
        ], cwd=root, env=build_environment(work), check=True)

        executable = package / f"{NAME}.exe"
        exe_checksum = write_checksum(executable)
        manual = package / MANUAL
        shutil.copyfile(root / MANUAL, manual)
        archive_path = work / f"{NAME}.zip"
        with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
            for path in (executable, exe_checksum, manual):
                archive.write(path, arcname=f"{NAME}/{path.name}")
        archive_checksum = write_checksum(archive_path)

        extracted = work / "verify"
        with ZipFile(archive_path) as archive:
            archive.extractall(extracted)
        verified = extracted / NAME / executable.name
        if checksum(verified) != checksum(executable):
            raise RuntimeError("The extracted executable checksum does not match.")
        subprocess.run([str(verified), "--check"], cwd=verified.parent, check=True, timeout=60)

        dist = root / "dist"
        release = dist / NAME
        release.mkdir(parents=True, exist_ok=True)
        for path in (executable, exe_checksum, manual):
            publish_copy(path, release / path.name)
        publish_copy(archive_path, dist / archive_path.name)
        publish_copy(archive_checksum, dist / archive_checksum.name)
    print(dist / f"{NAME}.zip")


if __name__ == "__main__":
    main()
