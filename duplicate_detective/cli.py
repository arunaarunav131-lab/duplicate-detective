"""Command line: dupdetect scan | search | serve"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from .app import build_report, create_app
from .detector import Detector
from .embedders import EMBEDDERS, make_embedder
from .extractors import scan_repo, scan_workspace

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def main(argv=None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--embedder", choices=EMBEDDERS, default="tfidf")
    parser = argparse.ArgumentParser(prog="dupdetect", description="Find duplicate APIs across repositories.")
    commands = parser.add_subparsers(dest="command", required=True)

    scan = commands.add_parser("scan", parents=[common], help="print groups of likely duplicates")
    scan.add_argument("sources", nargs="+", help="a folder of repositories, or git URLs to clone")
    scan.add_argument("--threshold", type=float)
    scan.add_argument("--json", action="store_true")

    search = commands.add_parser("search", parents=[common], help="check whether an API already exists")
    search.add_argument("folder", type=Path)
    search.add_argument("query")

    serve = commands.add_parser("serve", parents=[common], help="open the web UI")
    serve.add_argument("folders", nargs="*", type=Path, help="folders of repositories (default: the samples)")
    serve.add_argument("--port", type=int, default=5000)

    args = parser.parse_args(argv)
    try:
        return {"scan": _scan, "search": _search, "serve": _serve}[args.command](args)
    except (OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


def _scan(args) -> int:
    endpoints = []
    for source in args.sources:
        if source.startswith(("https://", "ssh://", "git@")):
            endpoints += _clone_and_scan(source)
        else:
            endpoints += scan_workspace(Path(source))
    report = build_report(Detector(endpoints, make_embedder(args.embedder)), args.threshold)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(f"{len(report['endpoints'])} endpoints in {len(report['repos'])} repositories, "
          f"{len(report['groups'])} groups of likely duplicates\n")
    for group in report["groups"]:
        print(f"{group['score']:.2f}")
        for member in group["members"]:
            endpoint = report["endpoints"][member]
            print(f"      {endpoint['repo']:20}{endpoint['method']:7}{endpoint['path']}")
    return 0


def _clone_and_scan(url: str):
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / url.rstrip("/").removesuffix(".git").replace(":", "/").rsplit("/", 1)[-1]
        result = subprocess.run(["git", "clone", "--quiet", "--depth", "1", "--", url, str(target)],
                                capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f"could not clone {url}: {result.stderr.strip()}")
        return scan_repo(target)


def _search(args) -> int:
    detector = Detector(scan_workspace(args.folder), make_embedder(args.embedder))
    for i, score in detector.search(args.query):
        endpoint = detector.endpoints[i]
        print(f"{score:.2f}  {endpoint.repo:20}{endpoint.method:7}{endpoint.path}")
    return 0


def _serve(args) -> int:
    folders = args.folders or sorted(p for p in SAMPLES.iterdir() if p.is_dir())
    for folder in folders:
        if not folder.is_dir():
            raise RuntimeError(f"{folder} is not a folder")
    app = create_app({f.resolve().name: f for f in folders}, args.embedder)
    print(f"Duplicate Detective is running at http://127.0.0.1:{args.port}")
    app.run(host="127.0.0.1", port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
