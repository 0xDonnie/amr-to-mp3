#!/usr/bin/env python3
"""Drag-and-drop GUI for AMR to MP3 conversion.

Drop .amr files or folders on the window, or use the buttons to pick them.
MP3 output is written next to each source file.
"""
from __future__ import annotations

import concurrent.futures
import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD  # type: ignore
    DND_AVAILABLE = True
except ImportError:
    DND_AVAILABLE = False


BITRATES = ["96k", "128k", "192k", "256k", "320k"]


def find_ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


def collect_amr(paths: list[Path], recursive: bool = True) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        if p.is_file() and p.suffix.lower() == ".amr":
            out.append(p)
        elif p.is_dir():
            pattern = "**/*.amr" if recursive else "*.amr"
            out.extend(x for x in p.glob(pattern) if x.is_file())
    return sorted(set(out))


def convert_one(ffmpeg: str, src: Path, bitrate: str, overwrite: bool) -> tuple[Path, bool, str]:
    dst = src.with_suffix(".mp3")
    if dst.exists() and not overwrite:
        return src, False, "exists (skipped)"
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
    cmd = [
        ffmpeg, "-y" if overwrite else "-n",
        "-i", str(src),
        "-vn", "-codec:a", "libmp3lame",
        "-b:a", bitrate, "-ar", "44100",
        str(dst),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=creationflags)
    if r.returncode != 0:
        tail = (r.stderr or "").strip().splitlines()
        return src, False, tail[-1] if tail else "ffmpeg failed"
    return src, True, "ok"


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("AMR → MP3")
        self.root.geometry("640x460")
        self.root.minsize(520, 400)

        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.worker: threading.Thread | None = None
        self.cancel = threading.Event()

        self.bitrate = tk.StringVar(value="128k")
        self.overwrite = tk.BooleanVar(value=False)
        self.jobs = tk.IntVar(value=os.cpu_count() or 4)

        self._build()
        self._poll_events()

        if find_ffmpeg() is None:
            self._log("⚠ ffmpeg not found in PATH — install from https://ffmpeg.org/")

    def _build(self) -> None:
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="both", expand=True)

        self.drop = tk.Label(
            top,
            text=("Drop .amr files or folders here\n\n(or use the buttons below)"
                  if DND_AVAILABLE
                  else "Drag-and-drop not installed\n(pip install tkinterdnd2)\n\nUse the buttons below"),
            relief="ridge", borderwidth=2, bg="#f5f5f5", fg="#555",
            font=("Segoe UI", 11),
            height=6,
        )
        self.drop.pack(fill="both", expand=True, pady=(0, 8))

        if DND_AVAILABLE:
            self.drop.drop_target_register(DND_FILES)
            self.drop.dnd_bind("<<Drop>>", self._on_drop)

        btns = ttk.Frame(top)
        btns.pack(fill="x", pady=4)
        ttk.Button(btns, text="Select files…", command=self._pick_files).pack(side="left", padx=2)
        ttk.Button(btns, text="Select folder…", command=self._pick_folder).pack(side="left", padx=2)
        self.cancel_btn = ttk.Button(btns, text="Cancel", command=self._request_cancel, state="disabled")
        self.cancel_btn.pack(side="right", padx=2)

        opts = ttk.Frame(top)
        opts.pack(fill="x", pady=6)
        ttk.Label(opts, text="Bitrate:").pack(side="left")
        ttk.Combobox(opts, textvariable=self.bitrate, values=BITRATES, width=6, state="readonly").pack(side="left", padx=(4, 12))
        ttk.Label(opts, text="Jobs:").pack(side="left")
        ttk.Spinbox(opts, from_=1, to=32, textvariable=self.jobs, width=4).pack(side="left", padx=(4, 12))
        ttk.Checkbutton(opts, text="Overwrite existing .mp3", variable=self.overwrite).pack(side="left")

        self.progress = ttk.Progressbar(top, mode="determinate")
        self.progress.pack(fill="x", pady=(6, 4))

        self.log = tk.Text(top, height=10, wrap="none", state="disabled", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True)

        self.status = tk.StringVar(value="Ready.")
        ttk.Label(top, textvariable=self.status, anchor="w").pack(fill="x", pady=(4, 0))

    def _pick_files(self) -> None:
        files = filedialog.askopenfilenames(
            title="Select AMR files",
            filetypes=[("AMR audio", "*.amr"), ("All files", "*.*")],
        )
        if files:
            self._start([Path(f) for f in files])

    def _pick_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select folder containing .amr files")
        if folder:
            self._start([Path(folder)])

    def _on_drop(self, event) -> None:  # type: ignore[no-untyped-def]
        raw = self.root.tk.splitlist(event.data)
        self._start([Path(p) for p in raw])

    def _request_cancel(self) -> None:
        self.cancel.set()
        self.status.set("Cancelling…")

    def _start(self, inputs: list[Path]) -> None:
        if self.worker and self.worker.is_alive():
            self._log("Busy — wait for the current batch to finish.")
            return
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            self._log("ffmpeg not found — cannot convert.")
            return
        files = collect_amr(inputs)
        if not files:
            self._log("No .amr files in selection.")
            return

        self.cancel.clear()
        self.progress.configure(value=0, maximum=len(files))
        self._log(f"── Starting: {len(files)} file(s), {self.jobs.get()} jobs @ {self.bitrate.get()} ──")
        self.cancel_btn.configure(state="normal")

        args = (ffmpeg, files, self.bitrate.get(), self.overwrite.get(), self.jobs.get())
        self.worker = threading.Thread(target=self._run_batch, args=args, daemon=True)
        self.worker.start()

    def _run_batch(self, ffmpeg: str, files: list[Path], bitrate: str, overwrite: bool, jobs: int) -> None:
        ok = 0
        fail = 0
        skip = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(convert_one, ffmpeg, f, bitrate, overwrite): f for f in files}
            for fut in concurrent.futures.as_completed(futures):
                if self.cancel.is_set():
                    for pending in futures:
                        pending.cancel()
                    break
                src, success, msg = fut.result()
                if success:
                    ok += 1
                    self.events.put(("log", f"OK    {src.name}"))
                elif "exists" in msg:
                    skip += 1
                    self.events.put(("log", f"SKIP  {src.name}  ({msg})"))
                else:
                    fail += 1
                    self.events.put(("log", f"FAIL  {src.name}  ({msg})"))
                self.events.put(("tick", None))
        self.events.put(("done", (ok, fail, skip, self.cancel.is_set())))

    def _poll_events(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "log":
                    self._log(str(payload))
                elif kind == "tick":
                    self.progress.step(1)
                elif kind == "done":
                    ok, fail, skip, cancelled = payload  # type: ignore[misc]
                    tag = "Cancelled" if cancelled else "Done"
                    self.status.set(f"{tag}: {ok} ok, {fail} failed, {skip} skipped.")
                    self._log(f"── {tag}: {ok} ok, {fail} failed, {skip} skipped ──")
                    self.cancel_btn.configure(state="disabled")
        except queue.Empty:
            pass
        self.root.after(80, self._poll_events)

    def _log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")


def main() -> None:
    root = TkinterDnD.Tk() if DND_AVAILABLE else tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
