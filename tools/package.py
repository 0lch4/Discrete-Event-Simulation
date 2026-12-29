"""Packs the source code into the archives required by the project (D2.2 and D2.3)."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent.parent
ARCHIVES = {
    "D2.2_symulator.zip": ["src", "examples", "pyproject.toml", "README.md"],
    "D2.3_testy.zip": ["tests", "tools", "report", "pyproject.toml", "README.md"],
}


def main() -> None:
    target = ROOT / "deliverables"
    target.mkdir(exist_ok=True)
    for name, sources in ARCHIVES.items():
        with ZipFile(target / name, "w", ZIP_DEFLATED) as archive:
            for source in sources:
                path = ROOT / source
                for file in [path] if path.is_file() else sorted(path.rglob("*")):
                    skipped = "__pycache__" in file.parts or ".egg-info" in str(file)
                    if file.is_file() and not skipped:
                        archive.write(file, file.relative_to(ROOT))
            print(f"{name}: {len(archive.namelist())} files")


if __name__ == "__main__":
    main()
