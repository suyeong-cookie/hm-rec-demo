"""캐글에서 H&M 대회 데이터를 받아 data/raw 에 심볼릭 링크로 둔다.

인증은 ~/.kaggle/access_token, 대회 규칙 동의가 먼저 돼 있어야 한다.
받은 파일은 kagglehub 캐시에 남고, 다시 부르면 캐시를 쓴다.
"""
from pathlib import Path

from hmrec.config import RAW

COMPETITION = "h-and-m-personalized-fashion-recommendations"
FILES = ("articles.csv", "customers.csv", "transactions_train.csv", "images")


def link_into(src_dir: Path, raw_dir: Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        dst = raw_dir / f
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        dst.symlink_to((src_dir / f).resolve())


def download(raw_dir: Path = RAW) -> None:
    import kagglehub

    src = Path(kagglehub.competition_download(COMPETITION))
    link_into(src, raw_dir)


if __name__ == "__main__":
    download()
    for f in FILES:
        print(RAW / f, "→", (RAW / f).resolve())
