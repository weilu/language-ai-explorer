"""Command line entry point: `lae fetch|build|export|validate|all`."""
from __future__ import annotations

import argparse
import dataclasses
import logging
import sys
from pathlib import Path

import requests

from lae_pipeline.build import BuildResult, ModeMismatchError, build
from lae_pipeline.config import PipelineConfig
from lae_pipeline.export import export_bundle
from lae_pipeline.site import InvalidBundleError, assemble_site
from lae_pipeline.sources import byol, fineweb2, glottolog, iso639, joshi, omt, opus, worldbank
from lae_pipeline.validate import Floors, validate_bundle

log = logging.getLogger("lae")

FETCHERS = {
    "glottolog": glottolog.fetch_glottolog,
    "worldbank": worldbank.fetch_worldbank_countries,
    "fineweb2": fineweb2.fetch_fineweb2,
    "byol": byol.fetch_byol,
    "iso639": iso639.fetch_iso639,
    "joshi": joshi.fetch_joshi,
    "omt": omt.fetch_omt,
    "opus": opus.fetch_opus,
}
PATH_OPTIONS = ("raw_dir", "manual_dir", "reference_dir", "curated_dir", "dist_dir")


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--release-id")
    common.add_argument("--snapshot-date", help="version for date-pinned sources (World Bank, ISO, OPUS)")
    common.add_argument("--mode", choices=("production", "fixture"))
    for option in PATH_OPTIONS:
        common.add_argument(f"--{option.replace('_', '-')}", type=Path)

    parser = argparse.ArgumentParser(prog="lae", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", parents=[common], help="download pinned source snapshots")
    fetch.add_argument("--only", choices=sorted(FETCHERS), action="append")
    sub.add_parser("build", parents=[common], help="write curated tables")
    sub.add_parser("export", parents=[common], help="write the publication bundle")
    validate = sub.add_parser("validate", parents=[common], help="check an exported bundle")
    validate.add_argument("--expect-mode", choices=("production", "fixture"))
    site = sub.add_parser("site", parents=[common], help="assemble the static site from a web build and the bundle")
    site.add_argument("--web-dist", type=Path, required=True, help="web build directory or prebuilt .tar.gz")
    site.add_argument("--out", type=Path, help="site directory (default: <dist-dir>/site)")
    everything = sub.add_parser("all", parents=[common], help="fetch, build, export and validate")
    everything.add_argument("--skip-fetch", action="store_true")
    return parser


def _config(args: argparse.Namespace) -> PipelineConfig:
    overrides = {k: v for k in ("release_id", "snapshot_date", "mode", *PATH_OPTIONS)
                 if (v := getattr(args, k, None)) is not None}
    return dataclasses.replace(PipelineConfig(), **overrides)


def _fetch(cfg: PipelineConfig, only: list[str] | None) -> None:
    session = requests.Session()
    for name in only or FETCHERS:
        log.info("fetching %s", name)
        FETCHERS[name](session, cfg)
    log.info("UN census table: using the frozen snapshot %s (programmatic fetch is a TODO; see "
             "sources/undata.py)", cfg.undata_snapshot)


def _validate(cfg: PipelineConfig, expect_mode: str | None) -> int:
    # Floors are applied by validate_bundle only when the bundle itself is a production bundle.
    errors = validate_bundle(cfg.dist_dir / "data", expect_mode=expect_mode, floors=Floors())
    for error in errors:
        print(f"INVALID: {error}")
    if not errors:
        print(f"valid: {cfg.dist_dir / 'data'}")
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = _parser().parse_args(argv)
    cfg = _config(args)
    if args.command == "fetch":
        _fetch(cfg, args.only)
    elif args.command == "build":
        result = build(cfg)
        print(f"built release {result.release_id}: {len(result.tables)} tables, {result.qa_count} QA issues")
    elif args.command == "export":
        release = BuildResult.load(cfg)
        if args.mode is None:
            cfg = dataclasses.replace(cfg, mode=release.mode)
        try:
            print(f"exported {export_bundle(cfg, release)}")
        except ModeMismatchError as exc:
            print(f"ERROR: {exc}")
            return 1
    elif args.command == "validate":
        return _validate(cfg, args.expect_mode)
    elif args.command == "site":
        try:
            print(f"site: {assemble_site(args.web_dist, cfg.dist_dir / 'data', args.out or cfg.dist_dir / 'site')}")
        except InvalidBundleError as exc:
            print(f"ERROR: {exc}")
            return 1
    elif args.command == "all":
        if not args.skip_fetch:
            _fetch(cfg, None)
        export_bundle(cfg, build(cfg))
        return _validate(cfg, cfg.mode)
    return 0


if __name__ == "__main__":
    sys.exit(main())
