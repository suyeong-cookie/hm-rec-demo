#!/usr/bin/env bash
# 사용법: bash scripts/run_load.sh <이름>
# 동시 사용자 10, 50, 100, 200 을 단계마다 60초씩 돌려 docs/reports/load/<이름>/ 에 CSV 를 남긴다.
# compose 의 api 가 떠 있어야 한다. locust 컨테이너는 api 와 같은 네트워크에서 4코어로 돈다.
set -euo pipefail
name=${1:?이름을 주세요}
cd "$(dirname "$0")/.."
out=docs/reports/load/$name
mkdir -p "$out"
curl -sf http://127.0.0.1:18000/metrics > "$out/metrics_before.txt"
for u in 10 50 100 200; do
  echo "== 동시 사용자 $u =="
  HOST_UID=$(id -u) HOST_GID=$(id -g) LOAD_RUN="$name" docker compose --profile load run --rm -T locust \
    -f /mnt/locust/locustfile.py --headless -u "$u" -r 10 -t 60s \
    --host http://api:8000 --csv "/out/u$u" --only-summary
done
curl -sf http://127.0.0.1:18000/metrics > "$out/metrics_after.txt"
echo "결과 → $out"
