# 知序学堂

知序学堂是面向企业内部培训的学习平台。学员可以学习视频、PPTX 和 PDF 课件，记录笔记和学习进度。管理员可维护课程和账号，指派学习任务，按进度跟踪人员、导出未完成名单并催办。

在「任务管理 → 指派任务」可批量选择课程和学员，预览后按课程生成任务。管理员可在「用户管理」维护岗位，用于部门和岗位组合指派。常用新人课程可在「任务管理 → 入职包」保存，从任务管理或用户列表指派。

当前为单机容器试点。应用、转码和通知服务通过 Docker Compose 运行，共用一个持久化数据目录。当前版本见 [VERSION](VERSION)，各版本变更见 [更新日志](CHANGELOG.md)。

## v0.5.0 前端重构开发

多 Agent 或开发人员接手前请先阅读 [AGENTS.md](AGENTS.md)、[架构与接口约定](docs/ARCHITECTURE.md) 和 [重构路线与交接](docs/ROADMAP.md)，依据任务状态及共享基线继续开发。

重构分支在 `frontend/` 中维护 Vue 3 / TypeScript / Vite 源码，采用 Vue Router 与 Pinia，沿用现有 `/api/` 接口及 `dist/style.css` 的 Tahoe 主题。目前已完成全部 25 个核心页面的 Vue 源码迁移，覆盖学习首页、课程中心/详情、学习播放与笔记工具、我的学习、学习任务、学习路径、管理概览、课程管理与四步编辑器、课程测验、资源库、任务指派与详情、入职包、学习报表、组织权限、运营管理、个人/全站/钉钉/微信设置、操作日志与通知中心。默认入口 `/` 已切换为 Vue 构建产物（`dist/next/`，同时保留 `/next/` 兼容及 `/legacy` 回退入口）。待完成全量数据库集成回归后统一发布版本。

开发验证需先启动现有后端（默认 `http://127.0.0.1:8765`），然后运行：

```sh
cd frontend
npm install
npm test
npm run dev
```

访问 `http://127.0.0.1:5173/next/`，使用现有账号登录后打开该地址。若后端地址不同，可在启动前设置 `ACADEMY_BACKEND`。Vite 的代理包含登录、会话、API 及原有页面，开发期仍使用同源的会话和请求来源校验。

运行 `npm run build` 进行类型检查及构建，输出至 `dist/next/`，由原有容器镜像中的静态服务作为默认入口 `/` 提供服务（同时保留 `/next/` 兼容与 `/legacy` 旧版回退入口）。构建后再重建 `academy` 镜像，在 390、1280、1440 像素宽度验收两套页面。重构开发阶段先按 `frontend/package.json` 的固定版本安装，联网生成并核验 `package-lock.json` 后再纳入版本管理。

## 已有部署升级

`main` 包含最新集成的代码。部署前请核对 [VERSION](VERSION) 和 [更新日志](CHANGELOG.md)。带 `-rc.` 的版本是候选版，先在独立数据目录完成[试点验收](试点说明.md#试点验收)，再安排生产切换。

从 v0.4.14 或更早版本升级时，请先阅读[旧版升级步骤](试点说明.md#旧版升级)。首次升级涉及内置 PostgreSQL 密码轮换，回退需要配套的数据和配置备份。

## Windows 离线版

将 ZIP 解压到独立目录。使用 Docker Desktop 的 Linux 容器模式。入口按用途分开。

| 双击文件 | 用途 |
| --- | --- |
| `01-install.bat` | 创建空站点。已有数据或同名容器时退出 |
| `02-check-upgrade.bat` | 核对离线文件和镜像、原容器及其挂载。不会停止旧服务 |
| `03-upgrade.bat` | 在原目录更新部署文件，保留数据库、原课件和已有配置 |
| `04-start.bat` | 在实际运行目录应用最新的 `.env`，并显示运行版本和发布端口 |

从 v0.4.14、v0.4.20-rc.3、v0.4.20-rc.4 或 v0.4.20-rc.5 升级时，保留原容器供预检识别。运行 02，选择旧站点（也能选择含 `runtime` 的外层文件夹），确认具备可恢复备份后，在维护窗口运行 03。不要提前执行 `docker compose down`。只有同名默认项目、原目录内置 PostgreSQL 16 和本地 `data` 受支持。使用外置数据库、自定义数据目录或丢失原容器时请另行核对迁移方案。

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

使用 Python 3.9 或更新版本运行备份工具。默认备份位置为部署目录下的 `backups/`。正式部署建议把备份放到独立磁盘，并在新目录演练恢复。操作命令和维护窗口说明见[备份与恢复](试点说明.md#备份与恢复)。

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

在干净的 Git 工作区，用 Python 3.9+、Node.js 22 和 Docker Compose v2 运行以下命令。默认通过 Buildx 构建 Linux amd64 镜像，输出 ZIP 和 SHA-256 校验文件到仓库上级目录。

```sh
python3 -B scripts/windows/package.py
```

若本地有经核验的 rc.3 精简包且 Dockerfile、依赖清单和构建排除文件保持一致，可以通过 `--reuse-rc3 旧精简包路径` 复用固定的基础层。此方式要求本地 Git 保留基线提交。脚本校验原镜像归档摘要，按当前提交重新生成应用代码层和版本标签。打包过程不读取站点数据或打包本机配置。离线包仍需在独立 Windows 主机验证安装和升级。

## Git 维护

从 `main` 切出分支开发，按可独立验证的改动提交。涉及用户可见功能、部署或数据变更时，同一提交更新 `CHANGELOG.md` 的「未发布」段落。

```sh
git switch main
git pull --ff-only
git switch -c feature/course-improvement
node --test tests/frontend.test.cjs
git status --short
```

Python 接口和迁移回归需要 PostgreSQL 16 测试库。将 `DATABASE_URL` 指向独立测试数据库，安装 `requirements-container.txt` 中的 Python 依赖后，执行 `python3 -m unittest discover -s tests -q`。容器升级、重启和恢复演练见[试点说明](试点说明.md#试点验收)。

在一次性测试实例中，可运行 `python3 tests/smoke_http.py 8765 data/initial-passwords/admin.txt` 检查首次改密、登录及 Excel 导出。该脚本会修改测试管理员密码，切勿对生产实例执行。

发布时将「未发布」归入对应版本，同步更新 `VERSION` 和 `compose.yaml` 的默认镜像标签，合入 `main` 后为发布提交打同名 Git 标签。部署参数、运行数据和本机生成的压缩包由 Git 忽略。
