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
    [ -f "$1/.academy-volume" ] || [ -f "$1/postgres/PG_VERSION" ] || has_sqlite_database "$1"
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
    has_database "$source_dir" || fail "旧数据目录没有可识别的数据库：$source_dir"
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
containers=$(docker compose ps --all --quiet academy media-worker notification-worker)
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

# Compose lists dependency images on some versions. Remove known dependencies
# so an image missing for one service does not rebuild the other service.
service_image() {
    images=$(docker compose config --images "$1") || return "$?"
    selected=
    for candidate in $images; do
        [ "$candidate" != "${2:-}" ] && [ "$candidate" != "${3:-}" ] || continue
        [ -z "$selected" ] || [ "$selected" = "$candidate" ] ||
            fail "无法确定服务 $1 的镜像，请检查 Compose 配置。"
        selected=$candidate
    done
    [ -n "$selected" ] || fail "无法确定服务 $1 的镜像。"
    printf '%s\n' "$selected"
}

ensure_images() {
    postgres_image=$(service_image postgres)
    academy_image=$(service_image academy "$postgres_image")
    media_image=$(service_image media-worker "$postgres_image" "$academy_image")

    if ! docker image inspect "$postgres_image" >/dev/null 2>&1; then
        printf '%s\n' '本地缺少 PostgreSQL 镜像，正在拉取。'
        docker compose pull postgres
    fi

    set --
    docker image inspect "$academy_image" >/dev/null 2>&1 || set -- "$@" academy
    docker image inspect "$media_image" >/dev/null 2>&1 || set -- "$@" media-worker
    if [ "$#" -eq 0 ]; then
        printf '%s\n' '本地已有当前版本的镜像，跳过构建。'
        return
    fi
    printf '正在构建缺少的镜像（可复用 BuildKit 缓存）：%s\n' "$*"
    build_started=$(date +%s)
    docker compose build "$@"
    printf '镜像构建完成，耗时 %s 秒。\n' "$(( $(date +%s) - build_started ))"
}

printf '应用与转码共用数据目录：%s\n' "$data_dir"
if [ -n "$source_dir" ] && [ "$source_dir" != "$data_dir" ]; then
    case "$data_dir/" in "$source_dir/"*) fail '目标数据目录必须位于旧数据目录之外。' ;; esac
    if [ -z "$old_dir" ] && [ -z "$explicit_source" ] &&
        { [ -f "$source_dir/academy.sqlite3-wal" ] || [ -f "$source_dir/academy.sqlite3-shm" ]; }; then
        fail "旧 runtime 含 SQLite 日志文件。请确认原服务已停止，再用 --from 指定该目录：$source_dir"
    fi
    printf '将迁移数据库及全部媒体：%s → %s\n' "$source_dir" "$data_dir"
    # Cold file copy only. Never copy a running PostgreSQL data directory.
    ensure_images
    staging_dir=$(mktemp -d "$(dirname "$data_dir")/.zhixu-academy-migrate.XXXXXX")
    if [ -n "$old_dir" ]; then
        restart_containers=$running_containers
        docker compose stop notification-worker media-worker academy backup-export
    fi
    pg_id=$(docker compose ps --quiet postgres)
    if [ -n "$pg_id" ]; then
        restart_containers="$pg_id $restart_containers"
        docker compose stop -t 120 postgres
    fi
    if [ -d "$source_dir/postgres" ]; then
        [ -r "$source_dir/postgres" ] && [ -x "$source_dir/postgres" ] ||
            fail '无法读取源数据库目录，请使用具备冷备份权限的账号。'
        [ ! -e "$source_dir/postgres/postmaster.pid" ] ||
            fail '源 PostgreSQL 尚未正常停止，已取消迁移。请核实数据库状态。'
        if [ -n "$(ls -A "$source_dir/postgres")" ]; then
            [ -s "$source_dir/postgres/PG_VERSION" ] && [ -s "$source_dir/postgres/global/pg_control" ] ||
                fail '源 PostgreSQL 数据不完整，拒绝复制。'
        fi
    fi
    cp -pR "$source_dir/." "$staging_dir/"
    [ ! -e "$staging_dir/postgres/postmaster.pid" ] || fail '迁移期间数据库已重新启动，已取消迁移。'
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

secret_dir="$data_dir/.secrets"
mkdir -p "$secret_dir"
chmod 700 "$secret_dir"
if [ ! -e "$secret_dir/postgres" ]; then
    # Persist a retry marker before changing the credentials of a pre-existing cluster.
    if [ -d "$data_dir/postgres" ] && { [ ! -r "$data_dir/postgres" ] || [ -n "$(ls -A "$data_dir/postgres")" ]; }; then
        : >"$secret_dir/rotate-postgres"
    fi
    password=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
    [ "${#password}" = 64 ] || fail '无法生成数据库密码。'
    printf '%s\n' "$password" >"$secret_dir/postgres.new"
    unset password
    mv "$secret_dir/postgres.new" "$secret_dir/postgres"
fi
[ -s "$secret_dir/postgres" ] || fail '数据库密码文件为空，请从备份恢复。'
chmod 600 "$secret_dir/postgres"
mkdir -p "$data_dir/postgres" "${ACADEMY_BACKUP_DIR:-./backup}" "${ACADEMY_BACKUP_WORK:-./.backup-work}"
if [ -f "$secret_dir/rotate-postgres" ]; then
    docker compose stop notification-worker media-worker academy backup-export
    docker compose up -d --no-build --pull never --wait postgres
    # psql encrypts the password client-side. No secret in argv, SQL history or logs.
    docker compose exec -T postgres sh -ec '
        pw=$(cat /run/secrets/postgres)
        printf "%s\n%s\n" "$pw" "$pw" | psql -X -U zhixu -d zhixu -v ON_ERROR_STOP=1 -c "\password zhixu"
        PGPASSWORD="$pw" psql -X -h 127.0.0.1 -U zhixu -d zhixu -v ON_ERROR_STOP=1 -c "SELECT 1" >/dev/null
    '
    rm "$secret_dir/rotate-postgres"
fi
printf '%s\n' '镜像已就绪，正在启动容器并检查健康状态。'
startup_started=$(date +%s)
docker compose up -d --no-build --pull never --wait
printf '容器已就绪，启动耗时 %s 秒。\n' "$(( $(date +%s) - startup_started ))"

docker compose ps
printf '知序学堂 %s 已启动 http://%s:%s/\n' "$ACADEMY_VERSION" "${configured_host:-127.0.0.1}" "${configured_port:-8765}"
printf '首次启动会自动建库。数据目录里的 academy.sqlite3 会在库为空时导入。\n'
printf '首次初始化后请安全读取 %s/initial-passwords/admin.txt，登录并修改密码。\n' "$data_dir"
