import { Button } from '@/components/Button'
import { Panel } from '@/components/Panel'

type Props = {
  title: string
  description: string
}

/** Placeholder route body until the matching legacy view is migrated. */
export function StubPage({ title, description }: Props) {
  return (
    <>
      <div className="introhead">
        <div>
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
        <Button variant="primary">主按钮样式样例</Button>
      </div>
      <Panel>
        <p>
          此页为 Vite + React 迁移脚手架占位。视觉令牌与短主按钮 / 侧栏选中态取自
          <code> ui设计/规范.md </code>
          ，完整业务 UI 仍由后续切片从 <code>dist/</code> 迁入。
        </p>
        <p className="footnote" style={{ marginTop: 12 }}>
          登录页继续由 Python SSR 提供；生产静态目录仍由 academy 镜像的 PUBLIC（
          <code>dist/</code>）提供。
        </p>
      </Panel>
    </>
  )
}
