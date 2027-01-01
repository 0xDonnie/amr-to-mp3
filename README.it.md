# amr-to-mp3

**Italiano** · [English](README.md)

Convertitore veloce da AMR a MP3. È un semplice involucro Python attorno a `ffmpeg`, con elaborazione in parallelo dei file: si usa da riga di comando oppure con un'interfaccia grafica dove trascinare i file. Gli MP3 vengono scritti accanto a ogni file di partenza.

## Requisiti

- Python 3.8 o successivo
- [`ffmpeg`](https://ffmpeg.org/download.html) disponibile nel `PATH`
- *(facoltativo)* [`tkinterdnd2`](https://pypi.org/project/tkinterdnd2/) per trascinare i file nell'interfaccia: `pip install -r requirements.txt`

Verifica:
```bash
ffmpeg -version
```

## Interfaccia grafica (trascina i file)

```bash
python gui.py
```

Su Windows fai doppio clic su `gui.bat`. Trascina nella finestra i file `.amr` o una cartella, oppure usa i pulsanti **Seleziona file / Seleziona cartella**. Bitrate, conversioni in parallelo e sovrascrittura sono controlli a vista. Senza `tkinterdnd2` la zona di trascinamento è disattivata, ma i pulsanti funzionano.

## Riga di comando

Un singolo file:
```bash
python amr_to_mp3.py voice.amr
```

Un'intera cartella (senza sottocartelle) in una cartella di uscita specifica, a 192 kbps:
```bash
python amr_to_mp3.py ./recordings -o ./mp3 -b 192k
```

Con sottocartelle, sovrascrivendo gli MP3 esistenti, con 8 conversioni in parallelo:
```bash
python amr_to_mp3.py ./recordings -r -f -j 8
```

### Opzioni

| Opzione | Descrizione | Predefinito |
|---|---|---|
| `-o, --output DIR` | Cartella di uscita | accanto al file di partenza |
| `-b, --bitrate RATE` | Bitrate dell'MP3 (es. `96k`, `128k`, `192k`, `320k`) | `128k` |
| `-j, --jobs N` | Conversioni in parallelo | numero di core della CPU |
| `-r, --recursive` | Entra nelle sottocartelle | disattivato |
| `-f, --force` | Sovrascrive gli `.mp3` esistenti | disattivato |

## Come funziona

Ogni file in ingresso passa a `ffmpeg -codec:a libmp3lame`. Le conversioni girano in un pool di thread, così N file si elaborano in parallelo: ffmpeg rilascia il GIL, quindi la velocità cresce con i core e il disco.

## Licenza

MIT — vedi [LICENSE](LICENSE).
