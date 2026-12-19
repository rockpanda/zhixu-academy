# v0.5.0 重构路线与 Agent 交接

更新日期：2026-12-19（Asia/Shanghai）。每个 Agent 完成工作后更新对应任务条目和交接记录，保留已验证状态和实际提交点。

## 1. 版本及当前基线

| 项目 | 当前状态 |
|---|---|
| 稳定基线 | v0.4.20-rc.6，提交 `97966c5`（证书恢复、Windows 升级收尾） |
| 重构开发分支 | `feature/v0.5.0-refactor` |
| 预览镜像标签 | `v0.5.0-dev` |
| 新入口 | 默认 `/` 已切换至 Vue 构建产物（`/next/` 保留兼容，`/legacy` 保留旧版回退入口） |
| 源码状态 | 第一至第八阶段的 25 个 Vue 页面已迁移，第九阶段已完成全路由集成并将默认入口 `/` 切至 Vue 构建产物（`/legacy` 保留旧版回退），`/next/` 保留兼容。 |
| 最近验证 | 本轮 `vue-tsc` 和 Vite 生产构建通过（163 个模块）；Vue 测试 28/28、旧前端回归 16/16、Windows 离线部署自动化测试 20/20、证书单元测试 2/2。 |
| 待验证 | R00/R90：重建并启动预览容器，完成 390、1280、1440 像素浏览器验收、独立 PostgreSQL 16 集成测试和部署回退演练。 |
| 环境情况 | 本会话无法访问 Docker 套接字，默认端口 `8765` 未能连接；`test_frontend_preview.py` 受 Python 依赖缺失阻塞。现有依赖支持构建，但隔离目录的 `npm ci` 因 npm 镜像域名无法解析而未完成，离线缓存也缺少所需响应。 |

**交接优先事项：** 本地新工作树可从 `e9fdb76` 创建。继续完成预览与集成验收，记录成功复现的部署版本和测试结果。`VERSION` 当前为 `v0.4.20-rc.6`，正式发布时统一更新版本及镜像标签。

## 2. 既定阶段和功能状态

状态使用「源码已迁移」「开发中」「待开发」「已验收」。只有真实页面流程确认通过后，才标为已验收。

| 阶段 | 模块 | 当前状态 | 源码位置或实际入口 |
|---|---|---|---|
| 1. 基础架构 | Vue/TS/Vite、路由、Pinia、API、Tahoe 公共组件 | 源码已迁移、构建通过 | `frontend/`、`/next/` |
| 1. 基础架构 | 操作日志、通知中心 | 源码已迁移 | `AuditLog.vue`、`Notifications.vue` |
| 2. 组织权限 | 部门、用户、角色权限和密码重置 | 源码已迁移 | `Departments.vue`、`Users.vue`、`Roles.vue` |
| 3. 课程体系 | 课程中心、详情、管理列表与管理详情、分类标签、发布及回收站 | 源码已迁移 | `CourseCenter.vue`、`CourseDetail.vue`、`CourseManagement.vue`、`AdminCourseDetail.vue`、`CourseCatalogSettings.vue` |
| 3. 课程体系 | 资源库、分类、分片上传、转换与预览 | 源码已迁移 | `Resources.vue`、`ResourceCategories.vue`、`api/upload.ts` |
| 4. 课程与学习 | 四步课程编辑器、资源引用/替换、封面、字幕、草稿、审核与发布 | 源码已迁移 | `CourseEditor.vue`、`ResourcePicker.vue`、`CoverEditor.vue` |
| 4. 课程与学习 | 测验及答卷、我的学习、结业证书、学员任务 | 源码已迁移 | `QuizDialog.vue`、`MyLearning.vue`、`LearningTasks.vue` |
| 5. 学习播放 | 视频、PPT/PDF、学习进度、笔记等学习工具 | 源码已迁移 | `LearningPlayer.vue`、`VideoPlayerStage.vue`、`SlidePlayerStage.vue`、`LearningTools.vue`、`domain/study.ts` |
| 6. 培训体系 | 管理端任务指派、任务详情及催办、入职包、学习路径 | 源码已迁移 | `TaskManagement.vue`、`TaskDetail.vue`、`LearningPaths.vue`、`BatchAssignDialog.vue`、`OnboardingPacksDialog.vue`、`domain/tasks.ts` |
| 7. 首页及数据 | 学习首页、管理概览、学习报表与导出 | 源码已迁移 | `Home.vue`、`AdminHome.vue`、`Reports.vue`、`domain/reports.ts` |
| 8. 运营及系统 | 运营管理、个人设置、全站设置、登录页配置、钉钉及微信配置 | 源码已迁移 | `Operations.vue`、`Profile.vue`、`SiteSettings.vue`、`DingtalkSettings.vue` |
| 9. 集成发布 | 横向回归、性能、数据兼容、默认入口切换、部署回退 | 默认 `/` 已切至 Vue（保留 `/legacy` 回退）；待库测回归与发布 | `service/server.py`、`router.ts`、`navigation.ts`、`App.vue` |

## 3. 后续任务分工（建议并行工作包）

以下为计划任务，未指定实际承担的 Agent。协调者接到用户的并行开发授权后登记负责人。文件范围表示主要负责模块；如需改动其他模块，先同步给对应负责人或协调者。

| ID | 任务 / 主责 | 主要文件范围 | 依赖 / 完成标准 | 状态 | 负责人 |
|---|---|---|---|---|---|
| R00 | 集成与预览基线 | `frontend/package*.json`、`scripts/preview-refactor.command`、`tests/test_frontend_preview.py`、Docker/Compose | 完整构建、独立测试库回归、三种屏宽页面验收、共享基线提交 | 待验收 | 未分配 |
| R10 | 学习播放器及进度同步 | `frontend/src/pages/` 学习播放页、播放组件、学习同步模块；依赖 `dist/learner.js`、`dist/server-client.js`、`service/model.py` | 保留视频播放/字幕/清晰度/下载策略、PPT/PDF 预览、有效学习时长、断网重试、章节切换、续学及学习完成 | 源码已迁移 | 本轮 Agent |
| R11 | 学习工具与笔记 | 学习工具组件、笔记 API；参照既有 `learningTools()` 及服务器笔记接口 | R10 提供学习页集成入口；笔记历史、保存、重试、学习关联等原流程验收 | 源码已迁移 | 本轮 Agent |
| R20 | 培训任务管理 | 任务列表/详情/筛选/批量指派页面；`service/task_assign.py`、`task_admin.py` 作为契约来源 | 预览、重复指派跳过、指派确认、催办、期限调整、结束/撤回、导出和角色范围一致 | 源码已迁移 | 本轮 Agent |
| R21 | 入职包与学习路径 | 入职包组件、学习路径页面；`service/onboarding.py`、`learning_paths.py` | R20 接入指派入口；支持新建、编辑、归档、恢复、路径发布与学习进度 | 源码已迁移 | 本轮 Agent |
| R30 | 学习首页和管理概览 | 学习首页、管理概览组件；参照 `dist/learner.js` 的首页/概览逻辑 | 续学、推荐、精选、公告、待办数据和报表口径一致 | 源码已迁移 | 本轮 Agent |
| R31 | 学习报表和导出 | 报表页、日期筛选组件及领域计算；`service/report_export.py` | 学习记录、必修统计、筛选和 Excel 导出数据一致；权限和日期边界正确 | 源码已迁移 | 本轮 Agent |
| R40 | 运营和系统设置 | 运营、个人设置、全站设置、钉钉、微信界面；对应 `service/operations.py` 等接口 | 沿用既有公告、学习规则、登录页品牌、个人信息、安全及提醒流程 | 源码已迁移 | 本轮 Agent |
| R90 | 整体集成与发布 | `router.ts`、`navigation.ts`、`App.vue`、公共 API/组件、文档、发布脚本 | 所有任务验收后统一核对旧/新入口、数据、权限、性能和完整部署回退，版本发布 | 待验收 | 本轮 Agent |

R10、R20、R30、R31、R40 可在共同基线完成后独立开发；R11 与 R10、R21 与 R20 先约定接口再联调。协调者统一处理跨模块公共文件的变更和最终路由合并。

## 4. 任务认领与交接格式

领取任务时更新本表或对应任务记录的负责人、工作树/分支、范围和状态。需修改共享文件时记录意图，由协调者集成。每个 Agent 结束任务时追加一条交接记录，便于下一位从实际状态继续。代码、测试及文档发生变化时更新对应记录；不重复已经完成的阶段。

```markdown
### YYYY-MM-DD | Rxx | Agent 名称
- 分支/工作树：
- 基线提交：
- 完成内容：
- 主要改动文件：
- 接口/数据/迁移变更：
- 实际测试及结果：
- 验收状态：
- 提交 ID（如已提交）：
- 未完成事项及明确原因：
- 下一位 Agent 的入口/依赖：
```

## 5. 最近交接记录

### 2026-12-19 | R00 + R90 | 重构进度复核

- 分支与基线：`feature/v0.5.0-refactor` 的重构源码提交为 `e9fdb76`，预览标签为 `v0.5.0-dev`，原候选版基线是 `97966c5`。复核了 25 个 Vue 页面及 `/next/` 主导航集成。
- 实际验证：完整前端构建通过，Vue 测试 28 项、旧前端回归 16 项、Windows 离线部署自动化测试 20 项、证书单元测试 2 项均通过。
- 待验收：预览容器启动与真实浏览器流程、PostgreSQL 16 集成回归、部署回退、干净环境 `npm ci`。现有环境的阻塞见上方基线表。

### 2026-12-19 | R30 + R31 + R40 + R90 | 首页概览、学习报表、运营与系统设置及全路由集成

- 分支/工作树：`feature/v0.5.0-refactor`，基线提交 `97966c5`（叠加工作区第一至第六阶段未提交变更）。
- 完成内容：
  - 新增 `frontend/src/domain/reports.ts`：实现与 `dist/admin.js` / `dist/learner.js` 同口径的 `computeReportData`、`buildReportRows`、`reportDuration`、`homeStudyParts`、`featuredCourses`、`recommendedCourses` 与 `hasManagementWorkspace`。
  - 新增 R30/R31 页面：`Home.vue`（精选轮播与 6s 自动切换、学习概览三指标、通知公告弹窗、继续学习卡片直达 Vue `learn` 路由、分类推荐课程）、`AdminHome.vue`（培训统计、逾期任务与待审核折叠清单、部门必修完成率、管理快捷入口与批量指派入口）、`Reports.vue`（部门/日期/更多筛选、可移除筛选标签、4 项汇总卡、部门进度条分页、4 维度明细表与 `/api/report.xlsx` 导出）。
  - 新增 R40 页面：`Operations.vue`（公告列表、置顶/发布/受众增删改）、`Profile.vue`（192×192 头像裁剪上传与恢复默认、手机号/工号校验、改密与退出冲刷、ClawBot 微信绑定二维码轮询/验证码/测试/解绑）、`SiteSettings.vue`（学习规则与登录页文案/Logo/配图/背景上传及大图预览）、`DingtalkSettings.vue`（三步配置、回调复制与连接检查、读取钉钉部门与手动编号映射）。
  - 完成 R90 壳层与全路由集成：更新 `domain/navigation.ts`（全部主导航均已切至 `migrated: true`）、`router.ts`（根路径按 `hasManagementWorkspace` 跳转 `admin-home` 或 `home`，注册全部页面路由）、`App.vue`（全局课程搜索 `#global-form` 含 `⌘K`/`Ctrl+K` 快捷键、用户头像与个人设置跳转）及 `CourseCenter.vue` 查询同步。
- 主要改动文件：`frontend/src/domain/reports.ts`、`frontend/src/api/types.ts`、`frontend/src/api/client.ts`、`frontend/src/components/UiIcon.vue`、`frontend/src/pages/Home.vue`、`frontend/src/pages/AdminHome.vue`、`frontend/src/pages/Reports.vue`、`frontend/src/pages/Operations.vue`、`frontend/src/pages/Profile.vue`、`frontend/src/pages/SiteSettings.vue`、`frontend/src/pages/DingtalkSettings.vue`、`frontend/src/pages/CourseCenter.vue`、`frontend/src/router.ts`、`frontend/src/domain/navigation.ts`、`frontend/src/App.vue`、`frontend/tests/reports.test.ts`。
- 接口/数据/迁移变更：无后端及数据库变更，完全兼容既有 `/api/report.xlsx`、`/api/profile`、`/api/wechat/*`、`/api/announcement`、`/api/site-settings`、`/api/login-copy`、`/api/dingtalk-*` 接口。
- 实际测试及结果：`cd frontend && npm run build`（`vue-tsc --noEmit` + Vite 163 模块打包）通过；`npm test` 26/26 项通过（含新增 `reports.test.ts` 3 项）；`node --test tests/frontend.test.cjs` 16/16 项通过。
- 验收状态：全量页面源码已迁移并集成至 `/next/`（待重建预览容器并完成多尺寸真实页面、PostgreSQL 全量回归及发布前整体验收）。
- 未完成事项及明确原因：Docker 容器重建、390/1280/1440px 实机浏览器验收、PostgreSQL 集成测试及正式入口切换尚未在真实运行环境中执行。
- 下一位 Agent 的入口/依赖：配合用户在本地运行 `./scripts/preview-refactor.command`，按 390/1280/1440px 检查 `/next/` 全流程并运行 PostgreSQL 测试库完整回归，通过后按 `ROADMAP.md` 与 `README.md` 流程固化提交并决定正式切换。

### 2026-12-19 | R20 + R21 | 培训任务管理、入职包与学习路径

- 分支/工作树：`feature/v0.5.0-refactor`，基线提交 `97966c5`（叠加工作区第一至第五阶段未提交变更）。
- 完成内容：
  - 新增 `frontend/src/domain/tasks.ts` 及对应 API/类型定义：实现任务阶段与剩余天数计算、管辖范围任务过滤 `scopedTasks`、多条件筛选 `filterManagedTasks`、催办文案构造 `buildReminderText` 与提醒时间格式化；扩展 `academyApi` 接入批量指派预览/确认、任务详情/催办/变更、入职包增改归档、学习路径保存/发布/删除接口。
  - 新增公共组件 `UiChoiceList.vue`（可搜索多选清单）、`UiDateRange.vue`（含快捷预设与日历网格的日期范围选择器，可供 R31 学习报表复用）、`BatchAssignDialog.vue`（课程/人员/部门+岗位组合选人、预览人数、重复与无权人员跳过提示、幂等确认指派）及 `OnboardingPacksDialog.vue`（入职包列表、已归档切换、新建/编辑/归档/恢复及一键指派）。
  - 新增页面 `TaskManagement.vue`（`/assign`）、`TaskDetail.vue`（`/assign/:id`，含催办、复制催办文案、导出未完成名单、调整截止日期/结束/撤回及分组学员名单）与 `LearningPaths.vue`（同时覆盖学员 `/paths/:id?` 与管理端 `/path-admin/:id?`）。
  - 更新 `router.ts`、`domain/navigation.ts` 将 `assign`、`paths`、`path-admin` 切至 Vue 路由互链，并在 `Users.vue` 直接唤起 Vue 版 `OnboardingPacksDialog` 替代旧入口跳转。
- 主要改动文件：`frontend/src/domain/tasks.ts`、`frontend/src/api/types.ts`、`frontend/src/api/client.ts`、`frontend/src/components/UiIcon.vue`、`frontend/src/components/UiChoiceList.vue`、`frontend/src/components/UiDateRange.vue`、`frontend/src/components/BatchAssignDialog.vue`、`frontend/src/components/OnboardingPacksDialog.vue`、`frontend/src/pages/TaskManagement.vue`、`frontend/src/pages/TaskDetail.vue`、`frontend/src/pages/LearningPaths.vue`、`frontend/src/pages/Users.vue`、`frontend/src/router.ts`、`frontend/src/domain/navigation.ts`、`frontend/tests/tasks.test.ts`。
- 接口/数据/迁移变更：无后端及数据库变更，沿用 `/api/task-assignment-options`、`/api/task-assignment-preview`、`/api/task-assignment`、`/api/task-detail`、`/api/task-pending.xlsx`、`/api/remind`、`/api/task-change`、`/api/onboarding-packs`、`/api/onboarding-pack`、`/api/onboarding-pack-archive`、`/api/path`。
- 实际测试及结果：`cd frontend && npm run build`（`vue-tsc --noEmit` + Vite 148 模块打包）通过；`npm test` 23/23 项通过（含新增 `tasks.test.ts` 2 项）；`node --test tests/frontend.test.cjs` 16/16 项通过。
- 验收状态：源码已迁移（待重建预览容器并在 390/1280/1440px 下完成批量指派、任务变更、入职包与学习路径真实联调验收）。
- 未完成事项及明确原因：未执行 Docker 容器重建与真实浏览器全流程验收；R00 基线验收仍待处理。
- 下一位 Agent 的入口/依赖：可推进 R30（学习首页与管理概览）、R31（学习报表与导出，可直接复用 `UiDateRange.vue`）或 R40（运营与系统设置）。

### 2026-12-19 | R10 + R11 | 学习播放器、进度同步与学习工具

- 分支/工作树：`feature/v0.5.0-refactor`，基线提交 `97966c5`（叠加工作区第一至第四阶段未提交变更）。
- 完成内容：
  - 新增 `frontend/src/domain/study.ts`：复刻 `mergeRanges`、视频/课件达标判定 `qualifiesChapter`、视频清晰度/HLS 地址选择、笔记历史归一化与时间格式化、串行化学习时钟与断网队列 `createStudyCoordinator`（先冲刷上一章节进度再发起下一章节 `study-start`，4xx 拒收丢弃避免死循环重试），以及退出登录前同步冲刷钩子。
  - 扩展 `frontend/src/api/types.ts`、`frontend/src/api/client.ts`（`startStudy`、`saveProgress` keepalive、`saveNote`）及 `frontend/src/components/UiIcon.vue` 播放/音量/全屏/保存/下载/返回图标。
  - 新增 `LearningWatermark.vue`、`VideoPlayerStage.vue`（自定义控制条、倍速、清晰度切换、字幕轨、全屏与窗内全屏兜底、空格快捷键与防右键）、`SlidePlayerStage.vue`（16:9 渲染页与文本/插图兜底、左右键/PageUp/PageDown 翻页、全屏）、`LearningTools.vue`（笔记 Tab 与基于 `requestId` 的幂等保存重试、资料下载 Tab）。
  - 新增 `frontend/src/pages/LearningPlayer.vue`，注册 `/learn/:id/:chapter?` 路由与访问权限，更新 `App.vue` 退出前进度冲刷，并将 `CourseDetail.vue`、`AdminCourseDetail.vue` 的章节学习入口切至 Vue `learn` 路由。
- 主要改动文件：`frontend/src/domain/study.ts`、`frontend/src/pages/LearningPlayer.vue`、`frontend/src/components/VideoPlayerStage.vue`、`frontend/src/components/SlidePlayerStage.vue`、`frontend/src/components/LearningTools.vue`、`frontend/src/components/LearningWatermark.vue`、`frontend/src/components/UiIcon.vue`、`frontend/src/api/types.ts`、`frontend/src/api/client.ts`、`frontend/src/router.ts`、`frontend/src/domain/navigation.ts`、`frontend/src/App.vue`、`frontend/src/pages/CourseDetail.vue`、`frontend/src/pages/AdminCourseDetail.vue`、`frontend/tests/study.test.ts`、`frontend/tests/courses.test.ts`。
- 接口/数据/迁移变更：无后端及数据库结构变更，完全复用 `/api/study-start`、`/api/progress`、`/api/note`、`/api/stream/*`、`/api/media/*`、` /api/slide-image/*`。
- 实际测试及结果：`cd frontend && npm run build`（`vue-tsc --noEmit` + Vite 133 模块打包）通过；`npm test` 21/21 项通过（含新增 `study.test.ts` 6 项）；`node --test tests/frontend.test.cjs` 16/16 项通过。
- 验收状态：源码已迁移（待在重建预览容器后完成 390/1280/1440px 真实视频播放、PPT 翻页停留、章节切换、断网重试、笔记保存与课程完成联调验收）。
- 未完成事项及明确原因：未执行 Docker 容器重建与真实浏览器全流程验收；R00 预览验收与共享基线提交仍待处理。
- 下一位 Agent 的入口/依赖：可推进 R20（培训任务管理）、R30（学习首页与管理概览）、R31（学习报表与导出）或 R40（运营与系统设置），或配合用户完成 R00/R10/R11 真实浏览器验收后统一固化基线提交。

### 2026-12-19 | 第一至第四阶段 | 已有重构工作

- 分支：`feature/v0.5.0-refactor`，基线为 `97966c5`。
- 完成：基础 Vue 架构、组织权限、课程及资源管理、课程编辑器、测验、我的学习和学员任务。迁移入口为 `/next/`。
- 构建：用户本地 npm 安装成功；修复 `UiCell.vue` 脚本格式和 `CourseCatalogSettings.vue` 分类类型匹配问题后，完整 `npm run build` 成功。当前目录已有 `node_modules`、`package-lock.json` 及 `dist/next/` 构建产物；锁文件的全新安装重现仍待验证。
- 回归：16 项旧前端测试、15 项新前端测试通过。此前 20 项 Windows 离线测试、2 项证书测试通过。
- 运行：已提供 `scripts/preview-refactor.command` 本地构建更新脚本；Agent 环境访问 Docker 受限，正式记录中没有成功更新容器和真实页面验收的证据。
- 后续入口：优先 R00 完成共享重构基线，再并行推进 R10 学习播放器、R20 培训任务管理等任务。播放器的有效时长与服务端确认逻辑必须从旧实现保留；不得仅根据前端播放状态判定学习完成。
