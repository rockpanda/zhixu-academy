# 知序学堂架构与开发契约

本文作为 AGENTS.md 的技术参考，描述当前架构和功能契约。功能是否验收通过见 [ROADMAP.md](ROADMAP.md)。

## 1. 系统结构

```mermaid
flowchart TD
    Browser[浏览器] --> Legacy[旧版回退 /legacy]
    Browser --> Vue[Vue 默认入口 / 和兼容入口 /next/]
    Legacy --> API[Python WSGI API]
    Vue --> API
    API --> DB[(PostgreSQL 16)]
    API --> Media[课件与转换文件]
    Worker[媒体转换服务] --> DB
    Worker --> Media
    Notice[通知服务] --> DB
    Notice --> IM[微信等通知渠道]
    Notice --> Backup[恢复点与课件清单]
    Export[backup-export] --> DB
    Export --> Spool[临时数据库导出]
    Spool --> Notice
    Backup --> Offsite[独立文件备份软件]
    Media --> Offsite
```

### 单机恢复契约

- 超级管理员通过 `GET /api/backups` 读取摘要，`POST /api/backups` 提交 `settings`、`backup`、`verify`、`confirm`。没有在线覆盖恢复、密钥读取或外部文件路径参数。人工确认按恢复点保存，不能作为自动复制凭据。
- `service/backup_jobs.py` 在 notification-worker 中独立调度。状态目录为 `data/.recovery`，文件锁串行化命令与执行。内置数据库通过 `pg_export_snapshot()` 让资产清单和 `pg_dump` 使用同一快照。导出容器仅接收快照编号，使用已有 PostgreSQL 16 镜像，无 Docker 套接字权限。
- 正式数据库的 `/var/lib/postgresql/data` 绑定到站点的 `data/postgres`。仅运行客户端工具的 `backup-export` 用 1 MiB 的只读 `tmpfs` 覆盖镜像声明的同名卷，防止重建时分配匿名卷。导出文件仍写入共享的 `/spool`，完成后由通知服务归档到 `backup/`。
- `service/recovery.py` 的格式 2 使用 PostgreSQL 自定义归档、配置 JSON、对接凭据 JSON 及 SHA-256 清单。文件按恢复点编号关联，清单最后发布，退役时先移除清单。课件仅存大小和摘要，校验时重读实际内容。摘要用于发现意外损坏，恢复源必须可信。新格式不生成恢复密钥，不带入原 PostgreSQL 密码、登录会话、备份任务配置和人工核对记录。
- v0.5.22 的格式 1 只读兼容，认证清单和密文仍需原密钥。新旧格式共用列表，保留策略仅适用于新格式。首次切换格式时若已启用计划，后台在启动时生成首个新格式恢复点。旧密钥缺失不阻塞新备份。
- `settings.retention` 为 `count` 或 `week`。旧站缺省按原有 `keep` 份数保留。手动或自动备份成功后，后台按最新保存的策略清理。按周以本次清单的完成时间为基准，保留最近 168 小时内完成的所有恢复点，含边界。设置保存、仅扫描、校验和备份失败均不触发清理，发现新格式恢复点异常时暂停清理。
- 新机还原先在隔离容器和空目录核对版本及文件，导入数据库并处理未发送的通知。验收标志 `data/.recovery-hold` 未解除时暂停后台通知与 Windows 人员同步。详见 [Windows 恢复手册](../scripts/windows/recovery.txt)。

- 前端选型已确认采用 Vue 3、TypeScript、Vite、Vue Router、Pinia。新代码按照 Vue 模块维护，沿用 Tahoe 主题和现有业务界面布局。
- 后端采用 Python WSGI（`service/server.py`，生产容器使用 Gunicorn），PostgreSQL 16 持久化数据。媒体转换及通知分别由 worker 进程执行。部署由 Docker Compose 管理。
- 现有登录、首次改密、会话 Cookie、站内 `/api/` 接口保持兼容。Vue 与旧版共用会话及数据库。新页面使用 Vue Router 命名路由，菜单与访问规则由 `domain/navigation.ts` 统一维护。

- 学习空间与管理中心共用会话。使用路由的 `management` 标记选择导航，个人设置与通知中心沿用来访空间。根入口使用当前账号在本浏览器的空间偏好，已有权限校验优先于偏好，直接访问命名路由保持目标页面。
- 学员任务、管理任务分别通过 `learnerTasks` 和 `managedTaskRows` 与列表共用判定。工作台的章节完成人次仅统计报表可见范围内有完成日期的已完成章节，按上海日期展示。任务提醒以截止日为准，含未来三天内到期的任务。

## 2. 代码目录与职责

| 位置 | 职责 |
|---|---|
| `frontend/src/api/` | API 类型、同源请求、错误处理、分片上传等传输逻辑 |
| `frontend/src/domain/` | 领域计算、筛选、权限和编辑校验等可独立测试的 TypeScript 逻辑 |
| `frontend/src/stores/` | Pinia 会话及跨页面共享状态，集中刷新后端快照 |
| `frontend/src/components/` | 通用 Tahoe 组件和可复用业务组件 |
| `frontend/src/pages/` | 各页面的数据组合、表单及交互 |
| `frontend/src/router.ts`, `domain/navigation.ts`, `App.vue` | 路由、菜单、页面权限入口与应用壳 |
| `frontend/tests/` | API 契约及领域逻辑测试 |
| `dist/` | 既有应用源码、共享样式、媒体素材；`dist/next/` 为 Vue 构建产物 |
| `service/server.py` | WSGI 路由、会话、接口分发、资源访问与上传 |
| `service/model.py`, `db.py` | 核心状态查询、课程与学习记录、权限、数据库访问及初始化 |
| `service/accounts.py`, `catalog.py` | 账号生命周期、角色策略、课程分类、标签及部门 |
| `service/course_admin.py`, `assessment.py` | 课程发布与回收站、测验及结业证书 |
| `service/media.py`, `worker.py`, `pptx_preview.py` | 资源库、视频和课件转换、预览及资源安全 |
| `service/task_assign.py`, `task_admin.py`, `onboarding.py`, `learning_paths.py` | 批量指派、任务管理、入职包、学习路径 |
| `service/report_export.py`, `operations.py`, `engagement.py` | 报表导出、运营、系统设置与活动 |
| `service/sso_dingtalk.py`, `wechat.py`, `notification_worker.py` | 钉钉登录、微信提醒、通知投递 |
| `tests/`, `scripts/`, `compose.yaml` | 回归测试、维护及离线打包、容器部署 |

## 3. 接口与业务约束

### 会话、权限及数据范围

- `/api/state` 提供经过授权的快照。在 `stores/session.ts` 集中加载与刷新。页面根据权限、角色及允许范围呈现入口，服务端独立执行权限检查。
- 课程管理按课程编辑的授权范围及所属部门判断；学习只允许可见且已发布的课程。区分普通学员、培训管理员、部门管理员、审计和超级管理员权限。
- `me` 是当前会话的本地人员映射，不能当作数据库真实账号直接提交到不接受此格式的接口。API 字段以 `service/server.py` 和相关业务模块实际处理为准。
- 同源请求、首次改密、401 登录跳转及 CSRF 校验继续沿用。前端不用本地伪造账号、密码、角色或成绩。

### 数据生命周期和重试

- 课程、账号、角色、测验及设置更新时传递服务端要求的 revision；冲突时反馈冲突并刷新，保留已输入的有效信息供重新处理。
- 课程保存草稿、提交审核、审核退回、发布修订、上下架和回收站保留现有语义。永久删除和自动清理具有不可恢复影响，按已有确认流程执行。
- 上传集中在 `frontend/src/api/upload.ts`，256 MiB 分片，保持同一上传 ID 与已确认 offset，避免重试重新建资源。资源删除检查所有课程、草稿和回收站引用。兼容原视频、PPTX、PDF、VTT 和封面资源规则。
- 测验提交使用独立 attempt ID。结果不确定时重试同一份答卷，判分、考试次数与证书签发由服务器负责。证书每人每课程最多一张，保留个人历史记录。
- 学习进度是高风险迁移模块。先阅读 `dist/learner.js` 的 `mountLearning`、`dist/server-client.js` 的 `beginStudy` / `flushStudy` / `queueStudyWrite` 以及 `service/model.py` 的 `study_target` / `start_study` / `progress`。保留学习时钟、课程版本、章节绑定、可见性、有效观看范围、课件逐页停留、失败重试及服务端确认完成的逻辑。切换章节前完成前一章节的队列写入，不能让不同章节的时钟与进度写入交叉失序。
- 任务指派用现有批量预览及提交接口；重复指派、人员和课程范围、任务逾期及补充测验要求均保持原语义。报表和导出沿用同一统计口径。

## 4. Vue 页面维护

1. 阅读旧入口与现有测试，列出功能、许可状态、失败重试、边界和交互。先明确复用的 API 与组件。
2. 独立领域逻辑放在 `domain/`，类型放在 `api/types.ts`。请求走共享 API 客户端；页面负责编排，复用 `components/` 中的标准控件。
3. 路由注册及菜单入口同时更新，检查不同角色在直接访问 URL 时的授权逻辑。
4. 执行下面的验证清单，并在路线图登记状态。达到验收条件后由集成者处理合并和发布。

## 5. 构建、测试与验收

从仓库根执行：

```sh
cd frontend
npm install
npm run build
npm test
cd ..
node --test tests/frontend.test.cjs
```

`npm run build` 包含 `vue-tsc --noEmit` 及 Vite 打包；如安装/更新依赖，确认锁文件完整且可在独立环境重现安装。`dist/next/` 由 Vite 生成，Docker 构建时复制进入 academy 镜像。

快速 Python 回归（不依赖运行中的 PostgreSQL 的已知用例）：

```sh
python3 -m unittest discover -s tests -p 'test_windows*.py' -q
python3 -m unittest discover -s tests -p 'test_assessment_certificates.py' -q
```

完整接口回归可按 [README](../README.md#git-维护) 运行 `./scripts/test-postgres.sh`，或安装 `requirements-container.txt` 依赖，将 `DATABASE_URL` 指向独立 PostgreSQL 16 测试库后执行 `python3 -m unittest discover -s tests -q`。实际数据备份和恢复演练见[试点说明](../试点说明.md)。

Mac 本地预览：

```sh
./scripts/preview-refactor.command
```

脚本安装及构建前端、执行前端测试、构建 `v0.5.0-dev` 镜像并更新容器，保留现有 Compose 配置和数据目录。日常研发优先选择独立测试环境；用户实际使用环境的服务更新由授权的部署负责人执行。浏览器分别验收 390、1280、1440 像素宽度，检查正常、空态、错误、权限不足及关键写入后刷新恢复等状态。

## 6. 文档归属

- `AGENTS.md` 是 Agent 通用开发入口；本文记录相对稳定的架构及业务契约。
- `ROADMAP.md` 记录任务、责任范围、状态与交接。涉及任务状态的更新随代码一起完成。
- `CHANGELOG.md` 描述实际版本功能变化；`README.md` 和试点说明描述真实可运行的操作流程；`ui设计/规范.md` 描述公共组件与视觉验收标准。

### 人员批量管理

超级管理员通过 `POST /api/personnel` 调用。使用 `action=template` 下载空模板，`export` 提交账号数组 `ids`，均返回 Base64 编码的 XLSX。导入传 `content`（单表 XLSX 或 UTF-8 CSV 的 Base64，2 MB、200 人以内），批量修改传 `ids` 和 `batch`（部门、角色或状态）。`preview` 返回逐行结果和变更摘要 `token`，`apply` 携原数据和摘要，服务端重验权限、账号版本和变更内容后在一次事务中写入。摘要仅用于比较两次结果。

按账号匹配，空白字段保留原值。新账号必填账号、姓名、已有部门，默认启用和普通用户。角色列替换原角色，多值用顿号分隔。已删除账号须先单独恢复。导入不接收密码，新账号使用独立随机密码，管理员需重置后再通知本人。无表结构变更。

### Windows 本地用户清单

`POST /api/personnel` 的 `windows-list` 操作接收 Base64 编码的 `content`，返回候选人、来源行号、匹配部门及不可选原因。`preview` 和 `apply` 携带原始文件与 `windows` 对象（行号到部门名的映射）。服务端重新解析、检查同名冲突与可选性，复用人员预览和事务写入。清单不落盘，无跨服务器请求。此入口不绑定 Windows 身份。

### Windows 身份验证

学堂与 IIS 通过两个独立的 HTTPS 站点协作，详见[部署说明](windows-login.md)。`GET /auth/windows` 创建 180 秒内有效的请求，给浏览器设置独立的 Secure、HttpOnly、SameSite=Lax Cookie。IIS 使用本机身份认证结果经服务端 `POST /auth/windows/attest` 递交 SID，每个请求仅允许确认一次。学堂返回的随机码最长有效 45 秒。`GET /auth/windows/callback` 匹配发起登录的浏览器，原子消费回调码并复核 SID、用户状态与角色。Windows 与钉钉共用 SSO 会话创建逻辑，登录审计区分来源。

启动时幂等添加 windows_login 表及过期时间索引，保存短期请求的摘要、绑定身份与过期时间，下一次发起登录时清理过期记录。无历史账号回填。回退时旧版忽略该表。

### Windows 同步与钉钉通知

`POST /integrations/windows/sync` 使用独立于登录的同步密钥。Windows 只上送已授权 SID、全名、描述、启用状态及批次时间。按 SID 在 windows_sync 内原子推进时间戳，与账号写入同一事务。仅处理已有绑定，管理员、已停用、已删除用户均跳过。

任务指派、催办和到期提醒通过 task_notice 统一入队，ding_outbox 独立保存去重键、人员映射快照、状态与远端任务号。notification-worker 在事务外执行网络请求，发送前认领并复核权限。超级管理员专用 `GET /api/ding-notices` 只返回开关、配置状态、对应人数与最近 20 条摘要。两张表在启动时幂等创建。
