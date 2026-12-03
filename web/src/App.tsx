import { HashRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from '@/components/AppShell'
import { StubPage } from '@/pages/StubPage'

export default function App() {
  return (
    <HashRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route
            index
            element={
              <StubPage
                title="学习首页"
                description="React 路由与主题令牌已接通；业务首页尚未迁移。"
              />
            }
          />
          <Route
            path="courses"
            element={
              <StubPage title="课程中心" description="目录与筛选将在后续切片迁入。" />
            }
          />
          <Route
            path="my-learning"
            element={<StubPage title="我的学习" description="进度列表待迁移。" />}
          />
          <Route
            path="tasks"
            element={<StubPage title="学习任务" description="任务列表待迁移。" />}
          />
          <Route
            path="admin-home"
            element={
              <StubPage
                title="管理概览"
                description="管理后台与学习空间共用同一套令牌与外壳。"
              />
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </HashRouter>
  )
}
