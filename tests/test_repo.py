import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="git 저장소 밖(압축 해제본)")
def test_package_sources_are_not_gitignored():
    # 최상위 data/ 만 무시해야 한다. hmrec/data/ 코드는 저장소에 들어가야 한다.
    for f in ("hmrec/data/prepare.py", "hmrec/data/images.py", "hmrec/data/download.py"):
        r = subprocess.run(["git", "check-ignore", "-q", f], cwd=ROOT)
        assert r.returncode == 1, f"{f} 가 .gitignore 에 걸림"
    assert subprocess.run(["git", "check-ignore", "-q", "data/raw/x.csv"], cwd=ROOT).returncode == 0
