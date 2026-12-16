"""Use the same entry point for the EXE and the development launcher."""

from assetsuploader.__main__ import main


if __name__ == "__main__":
    raise SystemExit(main())
