# 知序学堂 · web（Vite + React + TypeScript）

前端迁移源码。视觉以仓库根目录 [ui设计/规范.md](../ui设计/规范.md) 为准；令牌在 `src/styles/tokens.css`。

当前为脚手架：外壳 + 哈希路由占位页。完整学员 / 管理业务仍在根目录 `dist/` 的旧 SPA，生产默认仍提供旧 `dist/`（见下方 Docker）。

## 本地开发

```sh
# 终端 1：按仓库 README 启动 academy（:8765）
./启动容器.command

# 终端 2：Vite 开发服务器（代理 /api、/login 等到 8765）
cd web
npm install
npm run dev
```

浏览器打开 Vite 提示的地址（默认 `http://127.0.0.1:5173`）。登录仍走 Python SSR（`http://127.0.0.1:8765/login`）。

## 构建

```sh
cd web
npm run build
```

产物在 `web/dist/`。

## 与 academy 静态目录的衔接

Python 从仓库 `dist/`（镜像内 `/app/dist`）读 `index.html`、`style.css` 和登录图。

- **默认（`ACADEMY_UI=legacy`）**：镜像继续 `COPY` 根目录 `dist/`，行为与现网一致。
- **切换 React（`ACADEMY_UI=react`）**：Docker 多阶段构建本包，把 `web/dist` 铺到 `/app/dist`，并保留旧 `style.css` 与 `assets/` 供登录 SSR。`index.html` 中的 `<!-- academy-bootstrap -->` 由 `service/server.py` 注入 `window.academyServer`。

组装脚本（本地预览用）：

```sh
./scripts/assemble-frontend.sh react   # 将 React 产物同步到 dist/（会改工作树）
./scripts/assemble-frontend.sh legacy  # 从 git 恢复 dist/（需干净策略，见脚本说明）
```
