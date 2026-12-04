export function paged(key, rows, pageSize) {
  const pages = Math.max(1, Math.ceil(rows.length / pageSize) || 1);
  const page = Math.min(window.zhixu.listPages.get(key) || 1, pages);
  window.zhixu.listPages.set(key, page);
  return {
    page,
    pageSize,
    total: rows.length,
    items: rows.slice((page - 1) * pageSize, page * pageSize),
  };
}

export function turn(key, page) {
  window.zhixu.listPages.set(key, page);
  window.__zhixu.touch();
}
