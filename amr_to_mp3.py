#!/usr/bin/env python3
"""Fast AMR to MP3 converter using ffmpeg with parallel processing."""
from __future__ import annotations

import argparse
import concurrent.futures
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        sys.exit("Error: ffmpeg not found in PATH. Install it from https://ffmpeg.org/")
    return exe


def convert_one(ffmpeg: str, src: Path, dst: Path, bitrate: str, overwrite: bool) -> tuple[Path, bool, str]:
    if dst.exists() and not overwrite:
        return src, False, "skipped (exists)"
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-y" if overwrite else "-n",
        "-i", str(src),
        "-vn",
        "-codec:a", "libmp3lame",
        "-b:a", bitrate,
        "-ar", "44100",
        str(dst),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        return src, False, result.stderr.strip().splitlines()[-1] if result.stderr else "ffmpeg failed"
    return src, True, "ok"


def collect_inputs(inputs: list[Path], recursive: bool) -> list[Path]:
    files: list[Path] = []
    for item in inputs:
        if item.is_file() and item.suffix.lower() == ".amr":
            files.append(item)
        elif item.is_dir():
            pattern = "**/*.amr" if recursive else "*.amr"
            files.extend(p for p in item.glob(pattern) if p.is_file())
    return sorted(set(files))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fast AMR to MP3 converter (parallel, ffmpeg-based).",
    )
    parser.add_argument("inputs", nargs="+", type=Path, help="AMR files or directories")
    parser.add_argument("-o", "--output", type=Path, help="Output directory (default: alongside source)")
    parser.add_argument("-b", "--bitrate", default="128k", help="MP3 bitrate (default: 128k)")
    parser.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 4, help="Parallel jobs")
    parser.add_argument("-r", "--recursive", action="store_true", help="Recurse into directories")
    parser.add_argument("-f", "--force", action="store_true", help="Overwrite existing MP3s")
    args = parser.parse_args()

    ffmpeg = find_ffmpeg()
    files = collect_inputs(args.inputs, args.recursive)
    if not files:
        sys.exit("No .amr files found.")

    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)

    def dst_for(src: Path) -> Path:
        if args.output:
            return args.output / (src.stem + ".mp3")
        return src.with_suffix(".mp3")

    print(f"Converting {len(files)} file(s) with {args.jobs} parallel job(s) @ {args.bitrate}...")
    start = time.time()
    ok = 0
    failed: list[tuple[Path, str]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {
            pool.submit(convert_one, ffmpeg, src, dst_for(src), args.bitrate, args.force): src
            for src in files
        }
        for i, fut in enumerate(concurrent.futures.as_completed(futures), 1):
            src, success, msg = fut.result()
            tag = "OK" if success else ("SKIP" if "skipped" in msg else "FAIL")
            print(f"[{i}/{len(files)}] {tag}  {src.name}  ({msg})")
            if success:
                ok += 1
            elif tag == "FAIL":
                failed.append((src, msg))

    elapsed = time.time() - start
    print(f"\nDone: {ok}/{len(files)} converted in {elapsed:.1f}s")
    if failed:
        print("Failures:")
        for src, msg in failed:
            print(f"  - {src}: {msg}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
