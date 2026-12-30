#!/bin/bash
# Run the Python suite with an ephemeral database and no access to the site.
set -euo pipefail
cd "$(dirname "$0")/.."

# An unmounted VOLUME from the Postgres image silently creates an anonymous disk.
ACADEMY_VERSION=$(cat VERSION)
export ACADEMY_VERSION
app=$(docker compose --env-file /dev/null -f compose.yaml config --format json | python3 -c '
import json, sys
services = json.load(sys.stdin)["services"]
for service, kind, readonly in [("postgres", "bind", False), ("backup-export", "tmpfs", True)]:
    mounts = [m for m in services[service]["volumes"] if m["target"] == "/var/lib/postgresql/data"]
    if len(mounts) != 1 or mounts[0]["type"] != kind or mounts[0].get("read_only", False) != readonly:
        sys.exit(f"{service} 的数据库目录挂载不符合预期，已停止测试。")
print(services["academy"]["image"])
')
docker image inspect "$app" >/dev/null || {
    echo "请先运行 docker compose build academy 构建当前版本的测试镜像。" >&2
    exit 1
}
db=
cleanup() {
    if [[ -n "$db" ]]; then
        docker rm -f "$db" >/dev/null
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

# The runner shares only this container's isolated loopback, with no published port.
password=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
db=$(POSTGRES_PASSWORD="$password" docker run --rm -d --pull never --network none \
    --mount type=tmpfs,dst=/var/lib/postgresql/data,tmpfs-size=536870912 \
    -e POSTGRES_PASSWORD -e POSTGRES_DB=academy_test postgres:16-alpine \
    postgres -c listen_addresses=127.0.0.1)
for ((attempt=0; attempt<60; attempt++)); do
    if [[ $(docker inspect --format '{{.State.Running}}' "$db") != true ]]; then
        echo "临时 PostgreSQL 已退出。" >&2
        exit 1
    fi
    if docker exec "$db" pg_isready -q -h 127.0.0.1 -U postgres -d academy_test; then
        break
    fi
    sleep 1
done
if ((attempt == 60)); then
    echo "临时 PostgreSQL 未能启动。" >&2
    exit 1
fi

# The >2 GiB upload test uses /tmp on the disposable container layer, not RAM.
# Mount only source and fixtures, never site data, secrets or the Docker socket.
mounts=()
for path in tests service scripts docs dist compose.yaml VERSION 启动容器.command; do
    mounts+=(--mount "type=bind,src=$PWD/$path,dst=/app/$path,readonly")
done
DATABASE_URL="postgresql://postgres:$password@127.0.0.1/academy_test" \
    docker run --rm --pull never --network "container:$db" --cap-drop ALL \
    -e DATABASE_URL -e ACADEMY_DATA=/tmp/academy "${mounts[@]}" \
    "$app" python -m unittest discover -s tests -q "$@"
