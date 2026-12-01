from hmrec.data.download import FILES, link_into


def test_link_into_makes_symlinks_and_is_idempotent(tmp_path):
    src, raw = tmp_path / "cache", tmp_path / "raw"
    src.mkdir()
    for f in FILES:
        (src / f).mkdir() if f == "images" else (src / f).write_text("x")
    link_into(src, raw)
    link_into(src, raw)
    for f in FILES:
        assert (raw / f).is_symlink() and (raw / f).resolve() == (src / f).resolve()
