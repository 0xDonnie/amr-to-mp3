# amr-to-mp3

**English** · [Italiano](README.it.md)

Fast AMR → MP3 converter. Pure Python wrapper around `ffmpeg` with parallel batch processing — available both as a CLI and a drag-and-drop GUI. MP3s are written next to each source file.

## Requirements

- Python 3.8+
- [`ffmpeg`](https://ffmpeg.org/download.html) available on `PATH`
- *(optional)* [`tkinterdnd2`](https://pypi.org/project/tkinterdnd2/) for drag-and-drop in the GUI: `pip install -r requirements.txt`

Check:
```bash
ffmpeg -version
```

## GUI (drag-and-drop)

```bash
python gui.py
```

On Windows double-click `gui.bat`. Drop `.amr` files or a folder onto the window, or use the **Select files / Select folder** buttons. Bitrate, parallel jobs, and overwrite are exposed as controls. Without `tkinterdnd2` the drop zone is disabled but the buttons still work.

## CLI

Single file:
```bash
python amr_to_mp3.py voice.amr
```

Whole folder (non-recursive) into a specific output directory at 192 kbps:
```bash
python amr_to_mp3.py ./recordings -o ./mp3 -b 192k
```

Recursive, overwrite existing MP3s, 8 parallel jobs:
```bash
python amr_to_mp3.py ./recordings -r -f -j 8
```

### Options

| Flag | Description | Default |
|---|---|---|
| `-o, --output DIR` | Output directory | alongside source file |
| `-b, --bitrate RATE` | MP3 bitrate (e.g. `96k`, `128k`, `192k`, `320k`) | `128k` |
| `-j, --jobs N` | Parallel conversions | CPU count |
| `-r, --recursive` | Recurse into subdirectories | off |
| `-f, --force` | Overwrite existing `.mp3` files | off |

## How it works

Each input is piped through `ffmpeg -codec:a libmp3lame`. Conversions run in a thread pool so N files process in parallel — ffmpeg releases the GIL so throughput scales with cores/disk.

## License

MIT — see [LICENSE](LICENSE).
