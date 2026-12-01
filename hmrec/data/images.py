"""상품 사진 경로 규칙과 서빙용으로 줄이기."""
from multiprocessing import Pool
from pathlib import Path

from PIL import Image

from hmrec.config import IMAGES_SMALL, RAW


def image_relpath(article_id: int) -> str:
    s = f"{article_id:010d}"
    return f"{s[:3]}/{s}.jpg"


def _resize_one(job: tuple[Path, Path, int]) -> int:
    src, dst, short_side = job
    if dst.exists():
        return 0
    with Image.open(src) as im:
        im = im.convert("RGB")
        w, h = im.size
        scale = short_side / min(w, h)
        if scale < 1:
            im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "JPEG", quality=85)
    return 1


def resize_all(src_dir: Path, dst_dir: Path, short_side: int = 256, workers: int = 32) -> int:
    jobs = [(p, dst_dir / p.relative_to(src_dir), short_side) for p in sorted(src_dir.rglob("*.jpg"))]
    if workers <= 1:
        return sum(map(_resize_one, jobs))
    with Pool(workers) as pool:
        return sum(pool.imap_unordered(_resize_one, jobs, chunksize=256))


if __name__ == "__main__":
    n = resize_all(RAW / "images", IMAGES_SMALL)
    total = sum(1 for _ in IMAGES_SMALL.rglob("*.jpg"))
    print(f"새로 줄인 사진 {n:,}장, 전체 {total:,}장 → {IMAGES_SMALL}")
