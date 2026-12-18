"""Generate only the requested deliverables from a Studio configuration."""

import argparse
import json
import sys
from pathlib import Path

import yaml

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from time_place_star_map.errors import AmbiguousLocationError
from time_place_star_map.export import generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, required=True, help="Studio YAML, JSON or .starmap file"
    )
    parser.add_argument("--format", choices=("png", "pdf", "svg", "both"), default="png")
    parser.add_argument(
        "--output", type=Path, default=Path("output/star-map"), help="Output path stem"
    )
    parser.add_argument(
        "--online", action="store_true",
        help="Send the place name to Nominatim for a configuration without coordinates.",
    )
    args = parser.parse_args()
    formats = ("png", "pdf") if args.format == "both" else (args.format,)
    stem = args.output
    if stem.suffix.lower() in (".png", ".pdf", ".svg"):
        if stem.suffix[1:].lower() not in formats:
            parser.error("Output extension conflicts with format.")
        stem = stem.with_suffix("")
    paths = {fmt: Path(f"{stem}.{fmt}") for fmt in formats}
    try:
        for path in paths.values():
            if path.exists():
                raise FileExistsError(f"Choose a new --output. File exists: {path}")
        text = args.config.read_text(encoding="utf-8")
        doc = (
            json.loads(text)
            if args.config.suffix.lower() in (".json", ".starmap")
            else yaml.safe_load(text)
        )
        files = generate(doc, formats, online=args.online)
        for fmt, path in paths.items():
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as f:
                f.write(files[fmt])
            print(path.resolve())
    except AmbiguousLocationError as exc:
        parser.error(
            str(exc)
            + "\n"
            + json.dumps([c.as_dict() for c in exc.candidates], ensure_ascii=False)
        )
    except Exception as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
