---
name: zhixu-ui
description: >-
  Applies the 知序学堂 frontend spec in ui设计/规范.md when changing layout,
  color, type, buttons, the sidebar, the login page, cover labels, the
  resource library, or video preview. Use when the user mentions UI, 样式,
  界面, 规范, 登录页, logo, 侧栏, 按钮, 封面, 资源库, 预览, 视频, or when
  editing dist/style.css and visual markup.
---

# 知序学堂界面

改可见界面之前，先读仓库里的 [ui设计/规范.md](../../../ui设计/规范.md)。那份文件是当前规范，本技能不另抄一份，避免两处漂移。

## 改样式

1. 以 `dist/style.css` 末尾已经生效的规则为准。新规则追加在文件末尾。
2. 短主按钮和选中导航是两套样式。黑色描边只属于选中导航。
3. 规范「已否决」一节里的做法不要加回去。
4. 用户改了视觉决定时，同一轮更新 `ui设计/规范.md`。

## 预览

资源库预览和课程章节预览关掉以后不能继续出声。资源库那段视频没有 `preview-video` 这个 id，不能只暂停那一个。换弹窗内容之前，以及弹窗关闭时，暂停弹窗里的每一段视频和音频，去掉 `src` 和 `<source>`，再 `load()`。学习页上正在看的课程视频在弹窗外，不要停。

## 核对

用计算后的样式和 `getBoundingClientRect` 核对位置与尺寸。登录标志的水平中点要落在 `.loginform` 的水平中点上。视频预览要先播放再关闭，确认已经暂停且进度不再增加。

`dist/` 打进 academy 镜像。改了 `dist/` 或 `service/` 之后重建镜像，再看 `http://127.0.0.1:8765/`。页面仍像旧版时，先强制刷新（样式地址带 `?v=`）。
