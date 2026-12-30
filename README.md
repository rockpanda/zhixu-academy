# 知序学堂

知序学堂是面向企业内部培训的学习平台。学员可以学习视频、PPTX 和 PDF 课件，记录笔记和学习进度。管理员可维护课程和账号，指派学习任务，按进度跟踪人员、导出未完成名单并催办。

在「任务管理 → 指派任务」可批量选择课程和学员，预览后按课程生成任务。管理员可在「用户管理」维护岗位，用于部门和岗位组合指派。常用新人课程可在「任务管理 → 入职包」保存，从任务管理或用户列表指派。

当前为单机容器试点。应用、转码、通知和备份服务通过 Docker Compose 运行。当前版本见 [VERSION](VERSION)，各版本变更见 [更新日志](CHANGELOG.md)。

## 单机备份和换机恢复

内置 PostgreSQL 的正式版站点默认每 15 分钟生成一个恢复点，本机保留 96 份。超级管理员可在「全站设置 → 备份与恢复 → 备份设置」选择「保留最近 7 天」或「按份数保留」。前者保留最近 168 小时内完成的所有自动和手动备份，每 15 分钟一次约为 672 份，不受 365 份上限影响。仅在下次备份成功后清理本地新格式恢复点。

从 v0.5.23 起，新备份无需单独的恢复密钥。**备份未加密，包含业务数据、对接配置和凭据。** 限制本机和 NAS 的读写权限。文件备份软件应将 `backup/`、`data/media/`、`data/rendered/` 成套复制到独立设备并保留历史版本。换机时在全新目录解压同版本完整包，运行 `08-restore.bat`，选择副本目录并填写恢复点编号。

v0.5.22 已有加密备份保持原样。若仍需恢复这些历史数据，请保留旧版完整包和原 `data/.secrets/recovery.key`。详见 [Windows 换机恢复手册](scripts/windows/recovery.txt)。

## 前端开发

开发前请阅读 [开发约定](AGENTS.md)、[架构与接口](docs/ARCHITECTURE.md) 和 [项目进度](docs/ROADMAP.md)。

Vue 3、TypeScript、Vite、Vue Router 和 Pinia 源码位于 `frontend/`。默认入口为 `/`，兼容 `/next/`。旧版可通过 `/legacy` 访问。两套界面共用后端和 `dist/style.css`，Vue 专用样式位于 `frontend/src/styles/theme.css`。

开发验证需先启动现有后端（默认 `http://127.0.0.1:8765`），然后运行：

```sh
cd frontend
npm ci
npm test
npm run dev
```

访问 `http://127.0.0.1:5173/next/`，使用现有账号登录后打开该地址。若后端地址不同，可在启动前设置 `ACADEMY_BACKEND`。Vite 的代理包含登录、会话、API 及原有页面，开发期仍使用同源的会话和请求来源校验。

运行 `npm run build` 进行类型检查并生成 `dist/next/`。重建 `academy` 镜像后，在 390、1280、1440 像素宽度检查页面。完整回归步骤见[构建、测试与验收](docs/ARCHITECTURE.md#5-构建测试与验收)。

## 已有部署升级

### 在线更新

超级管理员打开「管理中心 → 全站设置 → 系统更新」，点击「检查更新」。系统只读取 rockpanda/zhixu-academy 的 GitHub 最新正式 Release，成功结果缓存 60 秒。支持 v0.5.x，显示包大小、发布说明、下载及校验文件。页面不会停止服务或更改部署。

Windows 离线包部署请在服务器运行原站点 runtime 目录下的 05-online-update.bat。v0.5.20 可使用单独解压的更新工具。保持站点运行，确保 Docker Linux 容器能访问 GitHub API 和发布附件。工具自动定位本机默认 Compose 项目，使用已有镜像内的 Python 下载到独立临时目录。下载容器无法访问站点数据或 Docker 套接字。

1. 确认站点路径和目标版本。相邻版本优先选择增量包，跨版或增量不兼容时选完整包，直接回车取消。
2. 工具核对 HTTPS 发布来源、文件大小、GitHub 附件摘要及 SHA-256 文件，验证成功后启动原升级程序。预检会加载镜像。网络不通时仍可使用 02、03 离线流程。
3. 准备独立备份，预留临时目录、镜像和冷备空间。在维护窗口输入 Y 后停机、备份、升级并检查健康状态。失败时查看原目录 upgrade-history 和控制台提示。临时下载目录在退出时清理。
4. Git 部署继续使用下方脚本。网页检查的是正式 Release，Git 脚本检查的是 main 上的正式标签，两者在发布期间可能短暂不同。

### Mac / Linux Git 站点

已运行的 v0.5.x 站点可双击 [升级容器.command](升级容器.command)，或在仓库根目录执行下列命令。首次取得该入口需要先更新仓库文件。仅支持工作区干净、原四个容器正在运行、仓库内 `data/` 和内置 PostgreSQL 16 的部署。需要 Python 3.9+、Git、支持运行 TypeScript 测试的 Node.js（建议 22.18+）、npm 与 Docker Compose v2。

```sh
./升级容器.command --check
./升级容器.command
```

默认从 origin 获取 main 可达的最新 v0.5.x 正式标签，核对标签对象和 VERSION，仅允许快进。若远端标签落后，可在交互提示中输入 `LOCAL` 选择本机已提交源码，或在上述命令后追加 `--local` 跳过远端检查。构建仍可能需要网络。预检不会升级或停机。确认后先安装锁定依赖、执行测试和构建前端及镜像，全部通过才停机备份并切换服务。

**维护窗口** 内暂停全员访问、上传、转码和消息发送。提前另存独立备份，磁盘至少预留两份 data、64 MiB 余量及构建空间。成功后检查 `docker compose ps`、`docker compose images`、登录和已有课程。启动或健康检查失败会尝试还原冷备和原镜像，Git 源码保留目标版本。详见[升级恢复说明](试点说明.md#自动升级与回退)。

从 v0.4.14 或更早版本升级时，请先阅读[旧版升级步骤](试点说明.md#旧版升级)。首次升级涉及内置 PostgreSQL 密码轮换，回退需要配套的数据和配置备份。

## Windows 离线版

### 已有 v0.5.x 站点使用增量包

目标版本需高于当前正式版。将 `windows-incremental.zip` 解压到独立目录，保留原容器和旧站点的 `images.tar`。运行 `02-check-upgrade.bat`，脚本会复用旧镜像层，在新目录还原并校验完整镜像。缺少旧归档时会尝试从 Docker 导出。若无法匹配运行层，请换用同版本完整离线包。增量包只减少传输量，需预留至少 2 GB 临时空间、Docker 镜像空间及原数据两倍以上的备份空间。

预检通过且确认有可恢复备份后，在维护窗口运行 `03-upgrade.bat` 并选择同一旧站点。升级后在原站点核对版本、登录、课程和学习记录。

### 完整离线包

将 ZIP 解压到独立目录。使用 Docker Desktop 的 Linux 容器模式。入口按用途分开。

| 双击文件 | 用途 |
| --- | --- |
| `01-install.bat` | 创建空站点。已有数据或同名容器时退出 |
| `02-check-upgrade.bat` | 核对离线文件和镜像、原容器及其挂载。不会停止旧服务 |
| `03-upgrade.bat` | 在原目录更新部署文件，保留数据库、原课件和已有配置 |
| `04-start.bat` | 在实际运行目录应用最新的 `.env`，并显示运行版本和发布端口 |

从 v0.4.14、v0.4.20-rc.3 至 rc.6 或不高于目标版本的 v0.5.x 正式版升级时，保留原容器供预检识别。运行 02，选择旧站点（也能选择含 `runtime` 的外层文件夹），确认具备可恢复备份后，在维护窗口运行 03。03 会先校验冷备再更新，启动失败时尝试恢复旧数据和部署。不要提前执行 `docker compose down`。只有同名默认项目、原目录内置 PostgreSQL 16 和本地 `data` 受支持。使用外置数据库、自定义数据目录或丢失原容器时请另行核对迁移方案。

启动配置跟随实际站点，修改与 `compose.yaml` 同级的 `.env`。全新安装后通常为 `runtime/.env`，原地升级后仍在旧目录。再次启动使用该目录的 04，查看窗口的监听地址和端口。详见[离线部署说明](scripts/windows/README.txt)。

## 快速启动

在装有 Docker Engine 和 Docker Compose 的环境中克隆仓库后运行以下命令。首次构建需要访问基础镜像、Debian 和 PyPI 软件源。

```sh
git clone https://github.com/rockpanda/zhixu-academy.git
cd zhixu-academy
./启动容器.command
docker compose ps
curl -fsS http://127.0.0.1:8765/healthz
```

浏览器访问 `http://127.0.0.1:8765`。初次部署的管理员账号为 `admin`。部署人员可从 `data/initial-passwords/admin.txt` 读取临时密码。首次登录时，页面会引导管理员设置新密码。

课件和数据库都在产品目录的 `data/` 里：`data/media`、`data/rendered` 是文件，`data/postgres` 是 PostgreSQL 数据。部署、备份和旧库导入见 [试点说明](试点说明.md)。

需要微信学习提醒时，可在部署配置中启用 ClawBot 渠道。学员自行绑定，后台负责新任务、到期和催办提醒。详见[微信学习提醒](试点说明.md#微信学习提醒)。

容器版单个视频或课件默认最大 5 GiB。部署时可通过 `ACADEMY_COURSE_UPLOAD_MAX_GIB` 调整，详见[大文件上传](试点说明.md#大文件上传)。

## 运维

原有维护窗口工具使用 Python 3.9 或更新版本，输出目录为 `backups/`。它与在线恢复点 `backup/` 的格式和恢复步骤各自独立。详见[备份与恢复](试点说明.md#备份与恢复)。

```sh
python3 scripts/academy_ops.py status
python3 scripts/academy_ops.py backup
```

## 目录

| 路径 | 用途 |
| --- | --- |
| `dist/` | HTML、CSS、JavaScript 前端和配套资源 |
| `ui设计/` | 当前前端规范。改界面时先读 [规范](ui设计/规范.md) |
| `service/` | Python 应用、PostgreSQL 数据层、媒体处理、转码及通知进程 |
| `scripts/academy_ops.py` | 部署状态、备份、校验及独立恢复 |
| `tests/` | 接口、安装和持久化回归测试 |
| `Dockerfile`、`compose.yaml`、`requirements-container.txt` | 容器镜像、运行配置与 Python 依赖 |
| `data/` | 运行数据。`media/`、`rendered/` 为课件文件，`postgres/` 为数据库 |
| `启动容器.command` | 构建镜像、启动服务和迁移旧数据 |

## 打包 Windows 离线版

在干净的 Git 工作区，用 Python 3.9+、Node.js 22.18+ 和 Docker Compose v2 运行以下命令。打包前自动安装锁定依赖、测试并构建 Vue，封包前比对镜像内前端文件。默认通过 Buildx 构建 Linux amd64 镜像，输出 ZIP 和 SHA-256 校验文件到仓库上级目录。

```sh
python3 -B scripts/windows/package.py
```

当前支持 v0.5.x 正式版。默认同时生成完整包、增量包和各自的 SHA-256 文件，发布时将这四个文件一起上传。脚本从输出目录和仓库上级目录按版本号选择低于目标版本的最新完整包（`zhixu-academy-v0.5.N-windows-offline.zip`）。可用 `--incremental-base 旧版完整离线包路径` 指定其他基线。请保留上一版完整包。缺少基线、没有可复用的运行层或还原校验失败时，打包会报错退出。更新运行层时，增量包会包含变化的层，体积可能增大。

也可复用两个已核验的完整包单独生成，无需重新构建镜像。以下示例要求输出目录中没有同名产物。

```sh
python3 -B scripts/windows/incremental.py build ../zhixu-academy-v0.5.17-windows-offline.zip --base ../zhixu-academy-v0.5.11-windows-offline.zip
```

若本地有经核验的 rc.3、rc.6 精简包或 v0.5.17 完整包且 Dockerfile、依赖清单和构建排除文件保持一致，可以通过 `--reuse-runtime 旧精简包路径` 复用固定的基础层。此方式要求本地 Git 保留基线提交。脚本校验原镜像归档摘要，按当前提交重新生成应用代码层和版本标签。打包过程不读取站点数据或打包本机配置。离线包仍需在独立 Windows 主机验证安装和升级。

## Git 维护

从 `main` 切出分支开发，按可独立验证的改动提交。涉及用户可见功能、部署或数据变更时，同一提交更新 `CHANGELOG.md` 的「未发布」段落。

```sh
git switch main
git pull --ff-only
git switch -c feature/course-improvement
node --test tests/frontend.test.cjs
git status --short
```

Python 接口和迁移回归需要独立的 PostgreSQL 16 测试库。Mac / Linux 上已具备当前版本的 `academy` 镜像、`postgres:16-alpine`、Docker Compose 和 Python 3 时，在仓库根目录运行 `./scripts/test-postgres.sh`。脚本会核对数据库和备份导出容器的挂载，在隔离网络中使用临时内存库，不映射主机端口。测试容器只读挂载源码和测试素材，不挂载站点数据。大文件上传用例需要 Docker 有至少 3 GiB 的临时磁盘空间。测试结束自动清理本次创建的容器。

也可自行准备独立测试库，将 `DATABASE_URL` 指向该库，安装 `requirements-container.txt` 中的 Python 依赖后执行 `python3 -m unittest discover -s tests -q`。容器升级、重启和恢复演练见[试点说明](试点说明.md#试点验收)。

在一次性测试实例中，可运行 `python3 tests/smoke_http.py 8765 data/initial-passwords/admin.txt` 检查首次改密、登录及 Excel 导出。该脚本会修改测试管理员密码，切勿对生产实例执行。

发布时将「未发布」归入对应版本，同步更新 `VERSION` 和 `compose.yaml` 的默认镜像标签，合入 `main` 后为发布提交打同名 Git 标签。部署参数、运行数据和本机生成的压缩包由 Git 忽略。

### 从 Windows Server 本地用户清单新增人员

1. 在文件服务器的「计算机管理 → 本地用户和组 → 用户」中导出列表，选择 Unicode 制表符文本或 CSV。仅保留名称、全名、描述三列，可附加启用列。支持 UTF-16（带 BOM）、UTF-8 及 GB18030。单次最多 200 人、2 MB。
2. 在学堂用超级管理员打开「用户管理 → 导入人员」，将来源切到「Windows 本地用户」，选文件后点击「读取清单」。
3. 名称作为账号，全名为空时使用名称。描述与现有部门同名时自动匹配。勾选人员，为未匹配者补选部门。系统按名称排除常见内置账号、已存在和重复账号。启用列存在时仅允许明确启用的账号。没有启用列时，请人工排除停用、已改名的内置账号和服务账号。
4. 预览并确认后，学堂仅新增普通用户。已有账号及 Windows 服务器保持原样。管理员需在学堂重置新用户密码并单独通知本人。此功能没有自动同步或 Windows 登录能力。

### 可选 Windows 登录

[Windows Server 2022 双登录部署说明](docs/windows-login.md) 包含独立 IIS 组件配置、普通用户 SID 绑定、验证及撤回步骤。此功能默认关闭，需要在文件服务器和学堂分别配置。仓库中的 IIS 文件位于 `scripts/windows/iis`。

### 自动同步与工作通知

- [Windows 定时同步](docs/windows-login.md#可选的人员定时同步)按已批准 SID 更新普通用户资料。自动新增和停用分别控制。
- [钉钉工作通知](docs/dingtalk-notices.md)复用企业应用，单独配置任务消息接收人。可以在钉钉设置页刷新回执。两项功能均默认关闭。
