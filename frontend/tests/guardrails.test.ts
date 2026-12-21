import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { navigation, canAccessRoute } from '../src/domain/navigation.ts'
import type { Snapshot } from '../src/api/types.ts'

const srcDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../src')

function collectFiles(dir: string, ext: string): string[] {
  const results: string[] = []
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) results.push(...collectFiles(full, ext))
    else if (entry.name.endsWith(ext)) results.push(full)
  }
  return results.sort()
}

test('Vue components obey Tahoe UI guardrails (search, disclosures, icons, colors)', () => {
  const vueFiles = collectFiles(srcDir, '.vue')
  assert.ok(vueFiles.length >= 25)

  const iconSrc = fs.readFileSync(path.join(srcDir, 'components/UiIcon.vue'), 'utf8')
  const pathsBlock = iconSrc.slice(iconSrc.indexOf('const paths'), iconSrc.indexOf('}', iconSrc.indexOf('const paths')) + 1)
  const definedIcons = new Set([...pathsBlock.matchAll(/([A-Za-z0-9_]+)\s*:/g)].map(match => match[1]))

  const forbiddenWarmHex = ['#231a15', '#685a4f', '#9b3600', '#efd5c3', '#efe0d3', '#fff4ec', '#a82e25']

  for (const file of vueFiles) {
    const rel = path.relative(srcDir, file)
    const content = fs.readFileSync(file, 'utf8')

    // 1. Only UiSearch.vue (or App.vue #global-form with .filter-query) may render <input type="search">.
    if (rel !== 'components/UiSearch.vue') {
      for (const match of content.matchAll(/<input\b[^>]*type=["']search["'][^>]*>/g)) {
        const before = content.slice(Math.max(0, match.index! - 180), match.index)
        assert.match(before, /filter-query/, `${rel} renders raw <input type="search"> without .filter-query`)
      }
    }

    // 2. Every <details> outside UiDisclosure.vue must carry .ui-disclosure so native markers stay hidden.
    for (const match of content.matchAll(/<details\b([^>]*)>/g)) {
      assert.match(match[1], /ui-disclosure/, `${rel} has <details> without .ui-disclosure`)
    }

    // 3. Every static <UiIcon name="..." /> or icon="..." prop must reference a defined icon in UiIcon.vue.
    for (const match of content.matchAll(/(?:<UiIcon\b[^>]*?(?<!:)\bname|(?<!:)\bicon)=["']([A-Za-z0-9_]+)["']/g)) {
      assert.ok(definedIcons.has(match[1]), `${rel} references unknown icon '${match[1]}'`)
    }

    // 4. Reject forbidden legacy warm hex colors in Vue SFCs.
    const lower = content.toLowerCase()
    for (const hex of forbiddenWarmHex) {
      assert.ok(!lower.includes(hex), `${rel} contains forbidden legacy warm hex color ${hex}`)
    }
  }
})

test('every navigation route in domain/navigation.ts is registered and accessible to the appropriate user', () => {
  const routerSrc = fs.readFileSync(path.join(srcDir, 'router.ts'), 'utf8')
  const routeNames = new Set([...routerSrc.matchAll(/name:\s*'([a-z0-9-]+)'/g)].map(match => match[1]))

  const fullSnapshot: Snapshot = {
    user: { id: 'admin', name: '管理员', dept: '培训中心', role: '超级管理员', roles: ['超级管理员'] },
    state: {
      permissions: ['course.edit', 'task.assign', 'report.view'],
      accounts: [],
      rolePolicies: [],
      catalogKinds: ['department', 'category', 'tag'],
      paths: [],
      managedPaths: [],
      operationsManager: true,
      siteSettings: {},
      loginCopy: {},
      notices: [],
    },
    people: [],
    depts: ['培训中心'],
    subjects: [],
    tags: [],
  }

  const items = navigation(fullSnapshot).flatMap(group => group.items)
  assert.ok(items.length >= 16)
  for (const item of items) {
    assert.ok(canAccessRoute(fullSnapshot, item.route), item.route)
    assert.ok(routeNames.has(item.route), `nav route '${item.route}' missing from router.ts`)
  }
})

test('Vue components and theme.css prevent recurring layout/style regressions', () => {
  const vueFiles = collectFiles(srcDir, '.vue')
  const themeSrc = fs.readFileSync(path.join(srcDir, 'styles/theme.css'), 'utf8')

  for (const file of vueFiles) {
    const rel = path.relative(srcDir, file)
    const content = fs.readFileSync(file, 'utf8')

    // 1. No raw <select> or <input type="date"> in Vue templates; always use UiSelect / UiDatePicker / UiHeadFilter / UiDateRange.
    assert.doesNotMatch(content, /<select\b/, `${rel} uses raw <select>; replace with UiSelect or UiHeadFilter`)
    assert.doesNotMatch(content, /<input\b[^>]*type=["']date["']/, `${rel} uses raw type="date"; replace with UiDatePicker or UiDateRange`)

    // 2. Never merge .tablewrap and .library-table onto one wrapper element (breaks nested CSS & collapses columns).
    assert.doesNotMatch(content, /class=["'][^"']*\btablewrap\b[^"']*\blibrary-table\b/, `${rel} merges .tablewrap and .library-table on one node`)
    assert.doesNotMatch(content, /class=["'][^"']*\blibrary-table\b[^"']*\btablewrap\b/, `${rel} merges .library-table and .tablewrap on one node`)
  }

  // 3. Resources table keeps dedicated header wrapper and .library-actions cell gap class.
  const resourcesSrc = fs.readFileSync(path.join(srcDir, 'pages/Resources.vue'), 'utf8')
  assert.match(resourcesSrc, /class="resource-panel-head"/)
  assert.match(resourcesSrc, /class="library-actions"/)

  // 4. theme.css must enforce auto table layout, vertical .check blocks, closed popover hiding, and clean danger menu items.
  assert.match(themeSrc, /\.tablewrap\s+table\s*\{[^}]*table-layout:\s*auto\b/)
  assert.doesNotMatch(themeSrc, /width:\s*1%/, 'theme.css must not use width: 1% on table columns')
  assert.match(themeSrc, /\.check\s*\{[^}]*display:\s*flex\b/)
  assert.match(themeSrc, /:not\(:popover-open\)\s*\{[^}]*display:\s*none\b/)
  assert.match(themeSrc, /\.row-action-menu\s*>\s*\.btn:is\(\.danger/)
})
