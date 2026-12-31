#!/usr/bin/env bash
# First installation only. Existing instances are never changed by this wizard.
set -Eeuo pipefail
umask 077

fail() { printf '\n安装停止：%s\n' "$*" >&2; exit 1; }
[[ -t 0 && -t 1 ]] || fail '请在交互式 Bash 终端运行 bash install.sh。'
for command in docker; do
    command -v "$command" >/dev/null || fail "请先安装 $command。"
done
SOURCE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
cd -- "$SOURCE"
# Read only known data fields; never source a downloaded manifest.
declare -A release=()
while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    [[ -z $line || $line == \#* ]] && continue
    [[ $line == *=* ]] || fail '镜像清单格式错误。'
    key=${line%%=*}
    value=${line#*=}
    case $key in SCHEMA|STATUS|SOURCE_COMMIT|APP_IMAGE|INSTALLER_IMAGE) ;; *) fail '镜像清单包含未知字段。' ;; esac
    [[ ! -v release[$key] ]] || fail '镜像清单包含重复字段。'
    release[$key]=$value
done < "$SOURCE/deploy/images.env"
[[ ${#release[@]} == 5 && ${release[SCHEMA]:-} == 1 ]] || fail '镜像清单格式错误。'
[[ ${release[STATUS]:-} == ready ]] || fail '预构建镜像尚未发布；请使用文档中的高级源码安装流程。'
revision=${release[SOURCE_COMMIT]}
image=${release[APP_IMAGE]}
helper=${release[INSTALLER_IMAGE]}
[[ $revision =~ ^[0-9a-f]{40}$ ]] || fail '镜像源码提交格式错误。'
[[ $image =~ ^ghcr\.io/bbcjesus/bblife@sha256:[0-9a-f]{64}$ ]] || fail '应用镜像摘要格式错误。'
[[ $helper =~ ^ghcr\.io/bbcjesus/bblife-installer@sha256:[0-9a-f]{64}$ ]] || fail '安装工具镜像摘要格式错误。'
# Bind mounts must refer to this machine, not an accidentally selected remote daemon.
if [[ -n ${DOCKER_CONTEXT:-} ]]; then
    endpoint=$(docker context inspect "$DOCKER_CONTEXT" --format '{{.Endpoints.docker.Host}}')
else
    endpoint=${DOCKER_HOST:-$(docker context inspect --format '{{.Endpoints.docker.Host}}')}
fi
[[ $endpoint == unix://* ]] || fail '安装向导需要本机 Unix socket Docker 连接，不支持远程 Docker。'
docker compose version >/dev/null || fail '需要 Docker Compose v2。'
docker info >/dev/null 2>&1 || fail '无法连接 Docker；请检查服务与当前用户权限。'
[[ $(docker info --format '{{.OSType}}/{{.Architecture}}') =~ ^linux/(x86_64|amd64)$ ]] || fail '当前仅支持 Linux amd64 Docker。'

printf '\nBBLife 首次安装\n默认用于家庭局域网；不会修改防火墙、系统证书信任或其他应用。\n\n'
default_root="$(cd -- "$HOME" && pwd -P)/bblife"
read -r -p "安装目录 [$default_root]: " install_root
install_root=${install_root:-$default_root}
[[ $install_root =~ ^/[A-Za-z0-9_./-]+$ ]] || fail '请使用绝对路径，仅包含英文字母、数字、下划线、横线和斜杠。'
[[ /$install_root/ != *'/../'* && /$install_root/ != *'/./'* && $install_root != / ]] || fail '安装目录不能包含 . 或 .. 路径段。'
install_root=${install_root%/}
parent=${install_root%/*}
[[ -d ${parent:-/} ]] || fail '安装目录的上一级目录必须存在。'
cursor=$install_root
while [[ -n $cursor ]]; do
    [[ ! -L $cursor ]] || fail '安装路径不能经过符号链接。'
    cursor=${cursor%/*}
done
[[ ! -e $install_root ]] || fail "目录已存在，未修改。若已安装，请用 bash $install_root/manage.sh status 查看；未完成的安装请保留现场并另选新目录。"
parent=$(cd -- "${parent:-/}" && pwd -P)
install_root="${parent%/}/${install_root##*/}"
[[ $install_root/ != "$SOURCE/"* && $SOURCE/ != "$install_root/"* ]] || fail '数据目录必须与源码目录分开。'

printf '\n访问方式：1. 局域网 HTTP（默认，无需证书）  2. 局域网 HTTPS  3. 域名＋已有反向代理\n'
read -r -p '选择 [1]: ' choice
case ${choice:-1} in
    1|2)
        mode=lan
        if [[ ${choice:-1} == 1 ]]; then protocol=http; else protocol=https; fi
        read -r -p '本机局域网 IPv4（例如 192.168.1.20）: ' host ;;
    3) mode=proxy; protocol=https; read -r -p '访问域名（例如 life.example.com，不含 https://）: ' host ;;
    *) fail '请选择 1、2 或 3。' ;;
esac
if [[ $protocol == http ]]; then
    port_default=8000
    printf 'HTTP 不加密连接，仅用于可信局域网；公网访问请选择 HTTPS 或域名反代。\n'
else
    port_default=8441
fi
read -r -p "访问端口 [$port_default]: " port
port=${port:-$port_default}
[[ $port =~ ^[0-9]{1,5}$ && $port != 0* ]] || fail '端口必须是 1–65535 的整数。'
(( port <= 65535 )) || fail '端口必须是 1–65535 的整数。'
read -r -p '个人账户名 [bblife]: ' username
username=${username:-bblife}
[[ -n $host && $host != -* && $host != *$'\n'* && $host != *$'\r'* ]] || fail '请填写有效的访问地址。'

project="bblife-${RANDOM}-${RANDOM}"
reserved=0
may_have_started=0
dc() { docker compose --env-file "$install_root/compose.env" -f "$install_root/compose.selfhost.yaml" "$@"; }
finish() {
    result=$?
    if (( result != 0 && reserved )); then
        if (( may_have_started )); then dc stop app >/dev/null 2>&1 || true; fi
        printf '\n安装未完成，已保留 %s；不会删除数据或重新初始化。\n' "$install_root" >&2
    fi
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

verify_image() {
    local reference=$1 identity
    identity=$(docker image inspect --format '{{.Os}}/{{.Architecture}} {{index .Config.Labels "org.opencontainers.image.revision"}} {{index .Config.Labels "org.opencontainers.image.source"}}' "$reference")
    [[ $identity == "linux/amd64 $revision https://github.com/BBCjesus/BBLife" ]] || fail '镜像架构或源码身份与清单不符，未创建数据目录。'
}
printf '\n[1/5] 拉取固定版本安装工具…\n'
docker pull --platform linux/amd64 "$helper" || fail '安装工具拉取失败，未创建数据目录；请检查网络后重试。'
verify_image "$helper"
printf '\n[2/5] 拉取固定版本应用…\n'
docker pull --platform linux/amd64 "$image" || fail '应用镜像拉取失败，未创建数据目录；请检查网络后重试。'
verify_image "$image"
mkdir -m 0700 -- "$install_root"
reserved=1
: > "$install_root/.installing"
printf '\n[3/5] 准备 %s 独立配置…\n' "$protocol"
docker run --rm --pull never --network none --read-only --cap-drop ALL \
    --cap-add CHOWN --cap-add DAC_OVERRIDE --cap-add FOWNER \
    --security-opt no-new-privileges:true --pids-limit 64 --memory 256m \
    --tmpfs /tmp:rw,noexec,nosuid,size=16m,mode=1777 \
    --mount "type=bind,src=$install_root,dst=/installation" \
    "$helper" --host "$host" --mode "$mode" --protocol "$protocol" --port "$port" \
    --host-root "$install_root" --owner-uid "$(id -u)" --owner-gid "$(id -g)" \
    --source "$revision" --image "$image" --installer-image "$helper" --project "$project" --username="$username"
dc config --quiet
printf '\n[4/5] 创建个人账户（密码隐藏输入，两次一致）…\n'
account_options=(--username="$username")
start_script=deploy/start_server.py
if [[ $protocol == http ]]; then
    account_options+=(--http)
    start_script=deploy/start_http.py
fi
dc run --rm --pull never --no-deps app python -B deploy/selfhost.py initialize "${account_options[@]}"
dc run --rm --pull never --no-deps -T app python -B "$start_script" --check
printf '\n[5/5] 启动并检查 %s…\n' "$protocol"
may_have_started=1
dc up -d --no-build --pull never app
container=$(dc ps -q app)
[[ -n $container ]] || fail '未找到本次安装的应用容器。'
healthy=0
for (( attempt=0; attempt<45; attempt++ )); do
    state=$(docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "$container")
    if [[ $state == 'running healthy' ]]; then healthy=1; break; fi
    [[ $state == running* ]] || fail '应用已退出，请保留现场并查看本实例日志。'
    sleep 2
done
(( healthy )) || fail '健康检查超时；请检查本实例预检、端口及日志。'
: > "$install_root/.installed"
printf '\n安装成功。\n'
if [[ $mode == lan ]]; then
    printf '访问：%s://%s:%s/\n' "$protocol" "$host" "$port"
    if [[ $protocol == https ]]; then
        printf '首次访问前，在客户端核对并信任：%s/BBLife-CA.crt\n' "$install_root"
    fi
else
    printf '应用上游：https://127.0.0.1:%s/\n请在已有反向代理接入 https://%s/，步骤见安装文档。\n' "$port" "$host"
fi
printf '状态：bash %s/manage.sh status\n停止：bash %s/manage.sh stop\n启动：bash %s/manage.sh start\n' "$install_root" "$install_root" "$install_root"
printf '配置、证书与数据保存在安装目录；请独立备份。\n'
