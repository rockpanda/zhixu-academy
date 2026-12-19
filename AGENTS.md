# 知序学堂 Agent 开发约定（AGENTS.md）

适用范围：知序学堂 Git 仓库及子目录。任何 Agent 接手工作先读取本文件，再读取任务相关文档。用户在当前会话提供的明确要求优先。

## 1. 项目目标与必读资料

- 知序学堂是企业内部培训平台。`v0.5.0` 已完成 Vue 3 前端架构重构并切至默认入口 `/`（保留 `/legacy` 旧版回退与 `/next/` 兼容）。
- [架构与接口约定](docs/ARCHITECTURE.md)：技术栈、模块边界、数据与权限契约、迁移方式。
- [重构路线、任务状态与交接](docs/ROADMAP.md)：已完成部分、待办、依赖关系、多 Agent 任务分工和交接记录。每完成一项后更新其状态及实际验证结果。
- [前端规范](ui设计/规范.md)：统一 Tahoe 设计、组件和响应式验收。
- [README](README.md)、[试点说明](试点说明.md)、[CHANGELOG](CHANGELOG.md)：运行、部署、备份恢复、版本变更。

## 2. 接手与协作

1. 确认当前目录是本仓库（`git rev-parse --show-toplevel`），检查分支、`git status --short`、最近提交和路线图。已有未提交变更可能属于上一位 Agent 或用户。
2. 根据用户任务和路线图选取任务编号；并行时由协调 Agent 登记负责人、预期文件范围和依赖。在同一个文件上编辑前向协调者确认交接，避免并发覆盖。
3. 独立模块可在共享基线的不同工作树或任务分支开发；只有共享基线包含上一阶段重构源码时才创建。集成者负责路由、API 类型、公共组件、主题、依赖锁文件等跨模块改动的合并。当前工作树内的未提交改动要先保留。
4. 掌握现有入口、调用方和回归用例后再修改。优先提取和复用已有业务逻辑，保留用户现有的代码和数据。按职责完成整条业务链路，减少重复实现。
5. 验证完成后汇报修改文件、任务编号、测试结果、剩余风险和后续衔接，更新路线图。不把仅有源码或静态检查通过的页面标记成实际验收通过。避免未经授权的发布、数据库清理或覆盖其他 Agent 的工作。

## 3. 架构与开发边界

- Vue 3 + TypeScript + Vite + Vue Router + Pinia；原有 Python WSGI、PostgreSQL 16、媒体和通知服务及 Docker Compose 沿用。默认入口 `/` 已切换为 Vue 构建产物（`dist/next/`），保留 `/next/` 兼容及 `/legacy` 旧版回退入口。
- Vue 源码在 `frontend/src/`，按 `api`、`domain`、`stores`、`components`、`pages`、`router.ts` 划分。业务判断从组件中抽出后复用；接口统一在 `api/client.ts`、`api/types.ts` 及专用 API 模块维护。由 `router.ts` 与 `domain/navigation.ts` 一起控制路由和菜单，服务端仍负责最终权限检查。
- `dist/` 包含既有应用，`dist/next/` 为 Vue 构建产物，目录已忽略，不直接编辑或提交生成文件。只有兼容、路由交接和既有故障修复时修改对应的旧 JS；主题样式规范下的改动继续维护 `dist/style.css`。
- 尊重岗位、角色、管辖部门、课程可见范围、任务、课程版本与测验版本校验。写入、上传、进度同步和证书颁发保留并发、重试、幂等语义。涉及数据库结构或契约变化时考虑旧数据和部署回退。
- `data/`、`.env`、密码、运行日志、上传文件和临时产物不提交；验证用独立测试库和测试账号。

## 4. 验证与提交

- 新前端依赖使用 `frontend/package.json` 和 `package-lock.json`，安装后在 `frontend/` 运行 `npm run build`（含 `vue-tsc`）及 `npm test`。依赖调整同时检查锁文件。
- 在仓库根运行 `node --test tests/frontend.test.cjs`。后端修改执行相关 Python 单元和集成测试，完整命令与独立 PostgreSQL 测试库要求见 README 和架构文档。
- 本地预览可运行 `scripts/preview-refactor.command`，构建 `v0.5.0-dev` 镜像并启动现有 Compose 服务。实际页面确认前记录发布/部署状态。
- 按任务范围提交，说明对应任务编号、变更目的与验证结果。浏览器验收规则见下文；尚不能完成验收时保留工作及明确的交接状态，协调者在验证后处理基线提交。

## 5. 原有前端规范与验收要求

- 修改页面、弹窗、表单或交互前，先阅读 [前端规范](ui设计/规范.md)，并找一个同类已有页面作为参照。以 `dist/style.css` 末尾生效的 Tahoe 主题为唯一基线，新样式一律追加在文件末尾。
- 搜索、下拉、日期范围、折叠区、按钮、弹窗、状态、空态和分页必须复用现有组件及变量。新增样式只解决布局、间距和适配，作用域限定在对应页面或组件；全站主题改动需要有明确需求。
- **新增组件防漂移红线（禁止违反）**：
  - 搜索、折叠区、可搜索勾选列表、弹窗分组容器、提示条、勾选框和弹窗底栏，旧页面统一调用 `dist/ui.js` 中的公共组件（`uiSearch`、`uiDisclosure`、`uiChoiceList`、`uiSurface`、`uiBanner`、`uiCheck`、`uiField`、`uiDialogFooter`），不要手写裸控件 HTML。
  - 旧页面搜索框一律走 `uiSearch()`（输出 `.filter-query`），Vue 页面复用 `UiSearch`，禁止手写裸 `<input type="search">` 或给内部 `<input>` 加额外边框。
  - 旧页面折叠区一律走 `uiDisclosure()`（内置 `ui-disclosure` + `ic('down')` 旋转箭头），Vue 页面复用 `UiDisclosure`，禁止保留浏览器原生黑三角。
  - 禁止引入旧暖色硬编码色值（如 `#231a15`、`#685a4f`、`#9b3600`、`#efd5c3`、`#efe0d3`、`#fff4ec`、`#a82e25`）；统一使用 `var(--ui-*)` / `var(--ink)` / `var(--muted)` / `var(--accent-text)` / `var(--line)` / `var(--pale)` 及规范表语义色（危险 `#d70015`、警告 `#9a5b00`、成功 `#248a3d`）。
  - 旧页面弹窗内的列表/分组容器统一走 `uiSurface()` / `uiChoiceList()`，Vue 页面使用 `frontend/src/components/` 对应公共组件和 `ui-surface` 等共享类名，同一步骤只展示一个 `.btn.primary` 主按钮。
- 默认露出主操作和常用条件。低频条件收进「更多筛选」，当前条件可见、可移除。同一视图中相同入口或动作只放一次。
- 每次改动前端代码或样式后，必须先运行 `npm test`（`frontend/`，含 Vue 样式与结构护栏）和 `node --test tests/frontend.test.cjs` 通过自动样式与交互门禁；因为 `dist/`（含 `dist/next/`）打包进 Docker 镜像（不挂载），浏览器验收前必须重建 `academy` 镜像再在 390、1280、1440 像素宽度下核对改动页面和复用同组件的邻近页面。
- **Vue 前端样式防错清单（严禁重复踩坑，已纳入 `frontend/tests/guardrails.test.ts` 自动检查）**：
  1. **禁止裸原生 `<select>` 与 `<input type="date">`** ：一律使用 [UiSelect.vue](frontend/src/components/UiSelect.vue)、[UiHeadFilter.vue](frontend/src/components/UiHeadFilter.vue)、[UiDatePicker.vue](frontend/src/components/UiDatePicker.vue) 或 [UiDateRange.vue](frontend/src/components/UiDateRange.vue)，避免 macOS 弹出深灰高透系统菜单和焦点透色。
  2. **禁止 `table-layout: fixed` 搭配窄百分比/`width: 1%`、禁止把 `.tablewrap` 和 `.library-table` 写在同一个节点上**：所有数据表格统一通过 `frontend/src/styles/theme.css` 使用 `table-layout: auto` + `.tablewrap { overflow-x: auto }`；资源库列表保持 `<div class="library-table"><div class="tablewrap"><table>` 嵌套结构，操作列必须带 `.library-actions` 或 `.actions` 间距容器，避免文本重叠或按钮零间距粘连。
  3. **`.check` 必须保持 `display: flex` 纵向独立成行**：需要横向排列的多选组（如 `.batch-checks`、`.editor-rule-toggles`）必须由外层 flex 容器控制 `gap`，禁止把 `.check` 本身改成 `inline-flex`。
  4. **操作菜单（`.row-action-menu`）危险项禁止继承 `.btn.danger` 实心底或边框**：`<UiButton danger>` 在菜单内必须保持透明底 + 语义红字 + 柔和红底悬停，避免白字粉底或刺眼红框。
  5. **浮层与弹窗保持 Tahoe 亮色磨砂玻璃（`rgba(255, 255, 255, 0.84–0.86)` + `blur(22px–24px)`）+ 显式隐藏关闭态（`:not(:popover-open) { display: none; }`）**：保证文字可读性与磨砂通透感兼顾，避免低透明度发灰透底。
  6. **修改代码或重新构建 `dist/next/` 后要让用户通过 `启动容器.command` 看到变化，必须递增 `VERSION`（及 `compose.yaml`）**：`启动容器.command` 会按 `VERSION` 检查镜像是否存在，版本号未变时会直接打印「本地已有当前版本的镜像，跳过构建」并沿用旧容器镜像。
- 先验证真实页面流程，再提交。视觉决定变化时，在同一次提交更新前端规范。具体复用方式和验收方法见该规范。
