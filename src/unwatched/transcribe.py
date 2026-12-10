"""Transcribe downloaded audio locally with faster-whisper."""

import logging
from functools import cache
from pathlib import Path

from unwatched.fetch import read_meta, update_meta

log = logging.getLogger("unwatched")


def audio_path(work: Path, code: str, posts: dict[str, dict]) -> Path | None:
    audio = next(iter(sorted((work / "audio").glob(f"{code}.*"))), None)
    if audio is not None:
        return audio
    local = posts.get(code, {}).get("local_media")
    if local and Path(local).exists():
        return Path(local)
    return None


def todo(work: Path, posts: dict[str, dict], only: set[str] | None) -> list[str]:
    codes = sorted(only) if only is not None else sorted(posts)
    out = []
    for code in codes:
        # only fetched posts: a kind the user opted out of has audio in the export but no meta
        if not (work / "meta" / f"{code}.json").exists():
            continue
        if audio_path(work, code, posts) is None:
            continue
        if only is None and (work / "transcripts" / f"{code}.txt").exists():
            continue
        if only is None and read_meta(work, code).get("transcribe_error"):
            continue  # a file whisper cannot decode; --only re-tries it on purpose
        out.append(code)
    return out


@cache
def _model(name: str):
    from faster_whisper import WhisperModel

    return WhisperModel(name, device="cpu", compute_type="int8")


def transcribe_file(path: Path, model: str, language: str | None) -> str:
    segments, _info = _model(model).transcribe(
        str(path),
        language=language,
        beam_size=5,
        vad_filter=True,
        condition_on_previous_text=False,
    )
    return "\n".join(s.text.strip() for s in segments)


def run_transcribe(
    work: Path,
    posts: dict[str, dict],
    model: str,
    language: str | None,
    only: set[str] | None,
) -> int:
    (work / "transcripts").mkdir(parents=True, exist_ok=True)
    done = 0
    for code in todo(work, posts, only):
        try:
            text = transcribe_file(audio_path(work, code, posts), model, language)
        except Exception as e:  # one undecodable download must not stop the run
            update_meta(work, code, transcribe_error=f"{type(e).__name__}: {e}"[-300:])
            log.warning("transcribe %s failed: %s", code, e)
            continue
        (work / "transcripts" / f"{code}.txt").write_text(text, encoding="utf-8")
        log.info("transcribed %s with %s (%d chars)", code, model, len(text))
        done += 1
    return done
