# 知序学堂

知序学堂是面向企业内部培训的学习平台。学员可以学习视频、PPTX 和 PDF 课件，记录笔记和学习进度。管理员可维护课程和账号，指派学习任务，查看学习报表。

当前为单机容器试点。应用和转码服务通过 Docker Compose 运行，共用一个持久化数据目录。当前版本见 [VERSION](VERSION)，各版本变更见 [更新日志](CHANGELOG.md)。

## 快速启动

在装有 Docker Engine 和 Docker Compose 的环境中克隆仓库后运行以下命令。首次构建需要访问基础镜像、Debian 和 PyPI 软件源。

```sh
git clone https://github.com/rockpanda/zhixu-academy.git
cd zhixu-academy
./启动容器.command
docker compose ps
curl -fsS http://127.0.0.1:8765/healthz
```

浏览器访问 `http://127.0.0.1:8765`。首次启动时，使用 `docker compose logs academy` 查看初始化管理员凭据，登录后修改初始密码。

镜像构建会先编译 `frontend/`。本机只用 Python 启动、并且刚改过前端时，先在 `frontend/` 执行 `npm ci && npm test && npm run build`。没改前端时，仓库里的 `dist/` 可以直接给 `python3 service/server.py` 使用。

课件和数据库都在产品目录的 `data/` 里：`data/media`、`data/rendered` 是文件，`data/postgres` 是 PostgreSQL 数据。部署、备份和旧库导入见 [试点说明](试点说明.md)。

容器版单个视频或课件默认最大 5 GiB。部署时可通过 `ACADEMY_COURSE_UPLOAD_MAX_GIB` 调整，详见[大文件上传](试点说明.md#大文件上传)。

## 目录

| 路径 | 用途 |
| --- | --- |
| `frontend/` | Vue 3 + Vite 前端。Phase 1 页面和外壳在这里，构建写入 `dist/` |
| `dist/` | 构建后的页面、样式、遗留脚本和配套资源 |
| `ui设计/` | 当前前端规范。改界面时先读 [规范](ui设计/规范.md) |
| `service/` | Python 应用、PostgreSQL 数据层、媒体处理和转码进程 |
| `tests/` | 接口、安装和持久化回归测试 |
| `Dockerfile`、`compose.yaml` | 应用和转码服务的镜像与运行配置 |
| `data/` | 运行数据。`media/`、`rendered/` 为课件文件，`postgres/` 为数据库 |
| `启动容器.command` | 构建镜像、启动服务和迁移旧数据 |

## Git 维护

从 `main` 切出分支开发，按可独立验证的改动提交。涉及用户可见功能、部署或数据变更时，同一提交更新 `CHANGELOG.md` 的「未发布」段落。

```sh
git switch main
git pull --ff-only
git switch -c feature/course-improvement
python3 -m unittest discover -s tests -q
git status --short
```

发布时将「未发布」归入对应版本，同步更新 `VERSION` 和 `compose.yaml` 的默认镜像标签，合入 `main` 后为发布提交打同名 Git 标签。部署参数、运行数据和本机生成的压缩包由 Git 忽略。
