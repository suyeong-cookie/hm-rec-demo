#!/usr/bin/env bash
# 사용법: bash scripts/run_load.sh <이름>
# 동시 사용자 10, 50, 100, 200 을 단계마다 60초씩 돌려 docs/reports/load/<이름>/ 에 결과를 남긴다.
# - u{N}_stats.csv 등: Locust 결과 (사용자는 1초 안에 다 띄워 늘리는 구간이 결과에 거의 섞이지 않게 함)
# - u{N}_metrics_before.txt / after.txt: 그 단계 직전·직후 서버 /metrics (단계별 서버 시간 계산용)
# compose 의 api 가 떠 있어야 한다. locust 컨테이너는 api 와 같은 네트워크에서 4코어로 돈다.
set -euo pipefail
name=${1:?이름을 주세요}
cd "$(dirname "$0")/.."
out=docs/reports/load/$name
mkdir -p "$out"
git rev-parse --short HEAD > "$out/commit.txt"
for u in 10 50 100 200; do
  echo "== 동시 사용자 $u =="
  curl -sf http://127.0.0.1:18000/metrics > "$out/u${u}_metrics_before.txt"
  HOST_UID=$(id -u) HOST_GID=$(id -g) LOAD_RUN="$name" docker compose --profile load run --rm -T locust \
    -f /mnt/locust/locustfile.py --headless -u "$u" -r "$u" -t 60s \
    --host http://api:8000 --csv "/out/u$u" --only-summary
  curl -sf http://127.0.0.1:18000/metrics > "$out/u${u}_metrics_after.txt"
done
echo "결과 → $out"
