"""Build and validate the Windows EXE and distribution ZIP."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from assetsuploader.layout import LOCAL_LAYOUT, read_layout  # noqa: E402
from tools.collect_licenses import collect as collect_licenses  # noqa: E402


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
    parser = argparse.ArgumentParser(description="Build the Windows EXE and ZIP.")
    parser.add_argument("--internal-profile", type=Path, metavar="FILE",
                        help="internal build: place this layout profile next to the EXE (never publish the result)")
    args = parser.parse_args()
    if os.name != "nt":
        raise SystemExit("Build this distribution with Windows Python.")
    internal = args.internal_profile
    if internal is not None:
        read_layout(internal)  # reject an invalid profile before spending time on the build
    root = Path(__file__).resolve().parents[1]
    icon = root / "assetsuploader" / "assets" / "AssetsUploader.ico"
    build_dir = root / "build" / "packaging"
    build_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="package-", dir=build_dir) as location:
        work = Path(location)
        package = work / NAME
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--onefile", "--console", "--noupx",
            "--hide-console", "hide-early", "--noconfirm", "--name", NAME,
            "--icon", str(icon), "--add-data", f"{icon}{os.pathsep}assetsuploader/assets",
            "--paths", str(root), "--workpath", str(work / "work"), "--specpath", str(work),
            "--distpath", str(package), str(root / "tools" / "app_entry.py"),
        ], cwd=root, env=build_environment(work), check=True)

        executable = package / f"{NAME}.exe"
        exe_checksum = write_checksum(executable)
        manual = package / MANUAL
        shutil.copyfile(root / MANUAL, manual)
        files = [executable, exe_checksum, manual]
        # License notices and texts go into the ZIP next to the EXE. The build stops if the inventory cannot be made.
        notices = package / "THIRD_PARTY_NOTICES.txt"
        shutil.copyfile(root / "THIRD_PARTY_NOTICES.txt", notices)
        if not collect_licenses(package, executable).is_file():
            raise RuntimeError("The license inventory could not be created.")
        files += [notices] + sorted(p for p in (package / "licenses").rglob("*") if p.is_file())
        if internal is not None:
            profile = package / LOCAL_LAYOUT
            shutil.copyfile(internal, profile)
            files.append(profile)
        archive_path = work / f"{NAME}.zip"
        with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, arcname=f"{NAME}/{path.relative_to(package).as_posix()}")
        archive_checksum = write_checksum(archive_path)

        extracted = work / "verify"
        with ZipFile(archive_path) as archive:
            archive.extractall(extracted)
        verified = extracted / NAME / executable.name
        if checksum(verified) != checksum(executable):
            raise RuntimeError("The extracted executable checksum does not match.")
        # Run in a folder without the checkout so only the profile next to the EXE can be found.
        checked = subprocess.run([str(verified), "--check"], cwd=verified.parent, check=True, timeout=60,
                                 capture_output=True, text=True)
        print(checked.stdout.strip())
        if f"profile: {'local' if internal is not None else 'demo'}" not in checked.stdout:
            raise RuntimeError("The packaged EXE did not load the expected layout profile.")

        dist = root / "dist"
        release = dist / NAME
        release.mkdir(parents=True, exist_ok=True)
        for path in files:
            target = release / path.relative_to(package)
            target.parent.mkdir(parents=True, exist_ok=True)
            publish_copy(path, target)
        publish_copy(archive_path, dist / archive_path.name)
        publish_copy(archive_checksum, dist / archive_checksum.name)
    print(dist / f"{NAME}.zip")
    print("INTERNAL build: contains the layout profile. Do not publish." if internal is not None
          else "PUBLIC build: demo layout only.")


if __name__ == "__main__":
    main()
