#!/bin/sh
set -eu
cd "$(dirname "$0")"

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

physical_dir() { (cd "$1" && pwd -P); }

has_sqlite_database() {
    [ -f "$1/academy.sqlite3" ] && [ -s "$1/academy.sqlite3" ] &&
        [ "$(head -c 15 "$1/academy.sqlite3")" = 'SQLite format 3' ]
}

# PostgreSQL 时代：数据卷以 .academy-volume 标记；仍识别旧 SQLite 以便迁移复制。
has_database() {
    [ -f "$1/.academy-volume" ] || has_sqlite_database "$1"
}

source_dir=
explicit_source=
if [ "$#" -ne 0 ]; then
    [ "$#" -eq 2 ] && [ "$1" = '--from' ] ||
        fail '用法：./启动容器.command [--from 旧数据目录的绝对路径]'
    case "$2" in
        /*) source_dir=$(physical_dir "$2") || fail "找不到旧数据目录：$2" ;;
        *) fail '请为 --from 使用旧数据目录的绝对路径。' ;;
    esac
    has_database "$source_dir" || fail "旧数据目录没有有效的 academy.sqlite3：$source_dir"
    explicit_source=$source_dir
fi

ACADEMY_VERSION=$(cat VERSION)
export ACADEMY_VERSION
compose_env=$(docker compose config --environment)
config_value() { printf '%s\n' "$compose_env" | sed -n "s/^$1=//p"; }
configured_dir=$(config_value ACADEMY_DATA_DIR)
configured_uid=$(config_value ACADEMY_UID)
configured_gid=$(config_value ACADEMY_GID)
configured_host=$(config_value ACADEMY_HOST)
configured_port=$(config_value ACADEMY_PORT)
unset compose_env
product_dir=$(physical_dir .)
data_dir=${configured_dir:-$product_dir/data}
case "$data_dir" in
    /*) ;;
    *) fail '请将 ACADEMY_DATA_DIR 设为绝对路径。默认使用产品目录下的 data。' ;;
esac

umask 077
data_dir=${data_dir%/}
[ -n "$data_dir" ] || fail '数据目录不能是文件系统根目录。'
parent=$(dirname "$data_dir")
mkdir -p "$parent"
if [ -d "$data_dir" ]; then
    data_dir=$(physical_dir "$data_dir")
else
    data_dir=$(physical_dir "$parent")/$(basename "$data_dir")
fi
[ "$data_dir" != / ] || fail '数据目录不能是文件系统根目录。'
export ACADEMY_DATA_DIR="$data_dir"
export ACADEMY_UID="${configured_uid:-$(id -u)}"
export ACADEMY_GID="${configured_gid:-$(id -g)}"

lock_dir="$data_dir.launch-lock"
mkdir "$lock_dir" || fail "另一个启动正在处理这个数据目录，请检查：$lock_dir"
staging_dir=
restart_containers=
cleanup() {
    status=$?
    if [ -n "$staging_dir" ]; then rm -rf "$staging_dir" || :; fi
    if [ -n "$restart_containers" ]; then
        # Container IDs returned by Compose contain no spaces.
        docker start $restart_containers >/dev/null || :
    fi
    rmdir "$lock_dir" || :
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

old_dir=
running_containers=
# Compose finds this project even when the containers were created from a different release folder.
containers=$(docker compose ps --all --quiet academy media-worker)
for container in $containers; do
    mount=$(docker inspect "$container" --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Type}} {{.Source}}{{end}}{{end}}')
    case "$mount" in
        'bind '/*) mounted_dir=${mount#bind } ;;
        *) fail '无法确认旧容器的 /data 数据挂载，请查明原部署的数据位置。' ;;
    esac
    if [ -d "$mounted_dir" ]; then mounted_dir=$(physical_dir "$mounted_dir"); fi
    [ -z "$old_dir" ] || [ "$old_dir" = "$mounted_dir" ] || fail '应用与转码容器正在使用不同的数据目录，请先核对原部署。'
    old_dir=$mounted_dir
    if [ "$(docker inspect "$container" --format '{{.State.Running}}')" = true ]; then
        running_containers="$running_containers $container"
    fi
done

if has_database "$data_dir"; then
    [ -z "$source_dir" ] || [ "$source_dir" = "$data_dir" ] ||
        fail "目标目录已有数据库，保留两套数据。当前配置指向：$data_dir"
    if [ -n "$old_dir" ] && [ "$old_dir" != "$data_dir" ]; then
        printf '将使用产品目录中的数据：%s。原容器数据位于：%s\n' "$data_dir" "$old_dir"
    fi
else
    [ ! -e "$data_dir" ] || { [ -d "$data_dir" ] && [ -z "$(ls -A "$data_dir")" ]; } ||
        fail "目标数据目录非空，且没有有效数据库：$data_dir"
    if [ -n "$old_dir" ]; then
        if [ -z "$source_dir" ]; then
            has_database "$old_dir" || fail "旧容器的数据目录里找不到有效数据库：${old_dir}。请用 --from 指定找回的原 runtime 或备份。"
            source_dir=$old_dir
        elif [ "$source_dir" != "$old_dir" ]; then
            printf '将使用 --from 指定的数据。原容器挂载位于 %s\n' "$old_dir"
        fi
    elif [ -z "$source_dir" ]; then
        if has_database ./runtime; then
            source_dir=$(physical_dir ./runtime)
        elif [ -d ./runtime ] && [ -n "$(ls -A ./runtime)" ]; then
            fail '旧 runtime 目录非空但没有有效的数据库，请先核对旧数据。'
        fi
    fi
fi

ensure_images() {
    images=$(docker compose config --images) || return "$?"
    [ -n "$images" ] || fail '未找到应用与转码镜像配置。'
    for image in $images; do
        if ! docker image inspect "$image" >/dev/null 2>&1; then
            docker compose build
            return "$?"
        fi
    done
    printf '%s\n' '本地已有当前版本的镜像，跳过构建。'
}

printf '应用与转码共用数据目录：%s\n' "$data_dir"
if [ -n "$source_dir" ] && [ "$source_dir" != "$data_dir" ]; then
    case "$data_dir/" in "$source_dir/"*) fail '目标数据目录必须位于旧数据目录之外。' ;; esac
    if [ -z "$old_dir" ] && [ -z "$explicit_source" ] &&
        { [ -f "$source_dir/academy.sqlite3-wal" ] || [ -f "$source_dir/academy.sqlite3-shm" ]; }; then
        fail "旧 runtime 含 SQLite 日志文件。请确认原服务已停止，再用 --from 指定该目录：$source_dir"
    fi
    printf '将迁移数据库及全部媒体：%s → %s\n' "$source_dir" "$data_dir"
    # Build first, then stop both writers and copy the whole SQLite and media directory as a unit.
    ensure_images
    staging_dir=$(mktemp -d "$(dirname "$data_dir")/.zhixu-academy-migrate.XXXXXX")
    if [ -n "$old_dir" ]; then
        restart_containers=$running_containers
        docker compose stop media-worker academy
    fi
    cp -pR "$source_dir/." "$staging_dir/"
    has_database "$staging_dir" || fail '迁移副本缺少有效数据库。'
    : >"$staging_dir/.academy-volume"
    if [ -d "$data_dir" ]; then rmdir "$data_dir"; fi
    mv "$staging_dir" "$data_dir"
    staging_dir=
    restart_containers=
else
    ensure_images
    mkdir -p "$data_dir"
    : >"$data_dir/.academy-volume"
fi

mkdir -p "$data_dir/postgres"
docker compose up -d --no-build --pull never --wait

docker compose ps
printf '知序学堂 %s 已启动 http://%s:%s/\n' "$ACADEMY_VERSION" "${configured_host:-127.0.0.1}" "${configured_port:-8765}"
printf '首次启动会自动建库。数据目录里的 academy.sqlite3 会在库为空时导入。\n'
printf '初始密码可运行 docker compose logs academy 查看。\n'
