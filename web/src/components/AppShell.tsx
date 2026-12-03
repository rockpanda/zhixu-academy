import { NavLink, Outlet } from 'react-router-dom'
import { readBootstrap } from '@/lib/academy'

const learnerLinks = [
  { to: '/', label: '学习首页', end: true },
  { to: '/courses', label: '课程中心' },
  { to: '/my-learning', label: '我的学习' },
  { to: '/tasks', label: '学习任务' },
]

/** Minimal chrome stub — full nav/permissions land in later migration slices. */
export function AppShell() {
  const boot = readBootstrap()
  const title = '知序学堂'
  const name = boot?.user?.name ?? '脚手架预览'

  return (
    <div className="shell">
      <a className="skip" href="#main">
        跳至主要内容
      </a>
      <aside className="sidebar" id="primary-sidebar">
        <a className="brand" href="#/" aria-label={`${title}首页`}>
          <span className="wordmark">{title}</span>
        </a>
        <nav className="side-scroll" aria-label="主导航">
          <div className="navgroup">学习空间</div>
          {learnerLinks.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className="navlink"
              // react-router sets aria-current="page" automatically
            >
              {link.label}
            </NavLink>
          ))}
          <div className="navgroup">管理后台</div>
          <NavLink to="/admin-home" className="navlink">
            管理概览
          </NavLink>
        </nav>
        <div className="sidefoot" style={{ padding: '14px 16px 18px' }}>
          <div className="meta">{name}</div>
        </div>
      </aside>
      <div className="area">
        <header className="topbar">
          <span className="workspace-label">学习空间</span>
          <span className="chip">React 脚手架</span>
        </header>
        <main tabIndex={-1} className="content" id="main">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
