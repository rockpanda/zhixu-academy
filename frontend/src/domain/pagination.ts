export function pageNumbers(page: number, total: number, pageSize: number): number[] {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const first = Math.min(Math.max(1, page - 2), Math.max(1, pages - 4))
  return Array.from({ length: Math.min(5, pages) }, (_, index) => first + index)
}
