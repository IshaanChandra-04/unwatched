from unwatched.posts import add_source
from unwatched.transcribe import audio_path, todo

SRC = {"kind": "dm", "name": "t", "via": "live", "ts": None}


def test_todo_skips_done_and_forces_only(tmp_path):
    posts = {}
    for code in ("AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC", "DDDDDDDDDDD"):
        add_source(posts, code, SRC)
    for d in ("audio", "transcripts", "meta"):
        (tmp_path / d).mkdir()
    for code in ("AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC", "DDDDDDDDDDD"):
        (tmp_path / "meta" / f"{code}.json").write_text("{}", encoding="utf-8")
    (tmp_path / "audio" / "AAAAAAAAAAA.m4a").touch()
    (tmp_path / "audio" / "BBBBBBBBBBB.m4a").touch()
    (tmp_path / "audio" / "DDDDDDDDDDD.mp4").touch()  # yt-dlp may leave audio in an mp4 container
    (tmp_path / "transcripts" / "BBBBBBBBBBB.txt").write_text("done", encoding="utf-8")
    assert todo(tmp_path, posts, None) == ["AAAAAAAAAAA", "DDDDDDDDDDD"]
    assert todo(tmp_path, posts, {"BBBBBBBBBBB", "CCCCCCCCCCC"}) == ["BBBBBBBBBBB"]
    assert audio_path(tmp_path, "CCCCCCCCCCC", posts) is None


def test_audio_path_prefers_local_media_for_archived(tmp_path):
    posts = {
        "archived-1": {
            "code": "archived-1",
            "url": None,
            "sources": [],
            "first_seen": "x",
            "local_media": str(tmp_path / "v.mp4"),
        }
    }
    (tmp_path / "v.mp4").touch()
    assert audio_path(tmp_path, "archived-1", posts) == tmp_path / "v.mp4"


def test_run_transcribe_skips_a_file_it_cannot_decode_and_does_not_retry(tmp_path):
    import json

    from unwatched.transcribe import run_transcribe

    (tmp_path / "meta").mkdir()
    (tmp_path / "audio").mkdir()
    (tmp_path / "meta" / "AAAAAAAAAAA.json").write_text('{"code": "AAAAAAAAAAA"}', encoding="utf-8")
    (tmp_path / "audio" / "AAAAAAAAAAA.m4a").write_bytes(b"not audio at all")
    posts = {"AAAAAAAAAAA": {"local_media": None}}
    assert run_transcribe(tmp_path, posts, "small", "en", None) == 0
    meta = json.loads((tmp_path / "meta" / "AAAAAAAAAAA.json").read_text(encoding="utf-8"))
    assert "transcribe_error" in meta
    assert not (tmp_path / "transcripts" / "AAAAAAAAAAA.txt").exists()
    assert run_transcribe(tmp_path, posts, "small", "en", None) == 0  # not tried again
