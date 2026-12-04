<script setup>
import { computed, onMounted } from "vue";
import { ui } from "./bridge.js";
import EmptyState from "./components/EmptyState.vue";
import { resolvePage } from "./routes.js";
import { icon } from "./icons.js";

const shell = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const nav = z.navModel();
  return {
    ...nav,
    collapsed: z.sidebarCollapsed,
    name: z.displayName,
    dept: z.myDept,
    role: z.roleLabel(),
    avatar: z.accountAvatar(),
    brand: z.brandLockup(),
    shortcut: z.searchShortcut,
    shortcutKeys: z.searchKeyShortcuts,
    connected: Boolean(z.connected),
    unread: (z.state.notices || []).filter((item) => !item.read).length,
  };
});

const page = computed(() => resolvePage(ui.route, ui.id));
const pageKey = computed(() => `${ui.route}:${ui.id}:${ui.ch}`);

onMounted(() => {
  window.__zhixu.ready = true;
  window.render();
});
</script>

<template>
  <div id="shell" :class="{ 'nav-collapsed': shell.collapsed, 'management-space': ui.admin }">
    <div class="shell">
      <button class="mobileveil" type="button" data-act="close-nav" aria-hidden="true" tabindex="-1" />
      <aside id="primary-sidebar" class="sidebar">
        <div class="brand-slot" v-html="shell.brand" />
        <button class="iconbtn mobile-close" type="button" data-act="close-nav" aria-label="收起导航"><span v-html="icon('x')" /></button>
        <nav class="side-scroll" aria-label="主导航">
          <div class="navgroup"><span>学习空间</span></div>
          <a
            v-for="item in shell.learning"
            :key="item.route"
            class="navlink"
            :href="`#/${item.route}`"
            :aria-current="shell.active === item.route ? 'page' : undefined"
            :title="item.label"
          >
            <span class="navicon" v-html="icon(item.icon)" />
            <span class="nav-label">{{ item.label }}</span>
            <span v-if="item.badge" class="badgecount">{{ item.badge }}</span>
          </a>
          <template v-if="shell.showAdmin">
            <div class="navgroup admin"><span>管理后台</span></div>
            <a v-if="shell.adminHome" class="navlink" href="#/admin-home" :aria-current="shell.active === 'admin-home' ? 'page' : undefined" title="管理概览">
              <span class="navicon" v-html="icon(shell.adminHome.icon)" />
              <span class="nav-label">{{ shell.adminHome.label }}</span>
            </a>
            <a v-for="item in shell.work" :key="item.route" class="navlink" :href="`#/${item.route}`" :aria-current="shell.active === item.route ? 'page' : undefined" :title="item.label">
              <span class="navicon" v-html="icon(item.icon)" />
              <span class="nav-label">{{ item.label }}</span>
            </a>
            <template v-if="shell.people.length">
              <div class="navgroup admin"><span>组织权限</span></div>
              <a v-for="item in shell.people" :key="item.route" class="navlink" :href="`#/${item.route}`" :aria-current="shell.active === item.route ? 'page' : undefined" :title="item.label">
                <span class="navicon" v-html="icon(item.icon)" />
                <span class="nav-label">{{ item.label }}</span>
              </a>
            </template>
            <template v-if="shell.settings.length">
              <div class="navgroup admin"><span>系统设置</span></div>
              <a v-for="item in shell.settings" :key="item.route" class="navlink" :href="`#/${item.route}`" :aria-current="shell.active === item.route ? 'page' : undefined" :title="item.label">
                <span class="navicon" v-html="icon(item.icon)" />
                <span class="nav-label">{{ item.label }}</span>
              </a>
            </template>
          </template>
        </nav>
        <div class="sidefoot">
          <button class="user-box" type="button" data-act="profile" aria-label="个人设置" title="个人设置">
            <span class="avatar" v-html="shell.avatar" />
            <span class="user-info"><b>{{ shell.name }}</b><small>{{ shell.dept }} · {{ shell.role }}</small></span>
            <span v-html="icon('down')" />
          </button>
        </div>
      </aside>
      <div class="area">
        <header class="topbar">
          <div class="crumb">
            <button type="button" class="iconbtn nav-toggle" data-act="toggle-nav" aria-controls="primary-sidebar">
              <span class="desktop-nav-icon" v-html="icon('sidebar')" />
              <span class="mobile-nav-icon" v-html="icon('menu')" />
            </button>
            <span class="workspace-label">{{ shell.workspace }}</span>
          </div>
          <div class="topactions">
            <form id="global-form" class="globalsearch filter-query">
              <span v-html="icon('search')" />
              <input type="search" name="query" aria-label="全局搜索课程" :aria-keyshortcuts="shell.shortcutKeys" placeholder="搜索课程、讲师…" autocomplete="off">
              <kbd aria-hidden="true">{{ shell.shortcut }}</kbd>
            </form>
            <button class="iconbtn" type="button" data-act="notifications" :aria-label="`通知中心，${shell.unread}条未读`">
              <span v-html="icon('bell')" />
              <i v-if="shell.unread" class="notice-dot" />
            </button>
            <span class="topdivider" />
            <button type="button" class="avatar topavatar" popovertarget="account-menu" aria-label="账户菜单" aria-haspopup="menu" v-html="shell.avatar" />
            <div id="account-menu" class="dropdown-popup row-action-menu account-menu" popover="auto" role="menu">
              <div class="account-menu-head"><b>{{ shell.name }}</b><small>{{ shell.dept }} · {{ shell.role }}</small></div>
              <button type="button" class="btn" role="menuitem" data-act="profile"><span v-html="icon('user')" />个人设置</button>
              <template v-if="shell.connected">
                <div class="menu-divider" />
                <button type="button" class="btn" role="menuitem" data-act="logout" data-danger><span v-html="icon('logout')" />退出</button>
              </template>
            </div>
          </div>
        </header>
        <main id="main" class="content" tabindex="-1">
          <div id="vue-page" :hidden="!ui.migrated">
            <EmptyState
              v-if="ui.migrated && !ui.allowed"
              level="page"
              title="当前角色没有此页面的访问权限。"
              :action="{ label: '返回学习首页', href: '#/home' }"
            />
            <component :is="page" v-else-if="page && ui.migrated" :key="pageKey" />
          </div>
          <div id="legacy-root" :hidden="ui.migrated" />
        </main>
      </div>
    </div>
  </div>
</template>
