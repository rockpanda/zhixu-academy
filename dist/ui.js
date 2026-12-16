// Shared Tahoe UI component primitives. Keep new pages and dialogs on these
// helpers so controls inherit one visual baseline and avoid style drift.

function uiSearch({
 tag = 'div',
 cls = '',
 name = '',
 value = '',
 placeholder = '',
 label = '',
 autocomplete = '',
 submitText = '',
 extra = '',
 attrs = '',
} = {}) {
 const aria = label || placeholder;
 const inputAttrs = [
  'type="search"',
  name ? `name="${esc(name)}"` : '',
  value !== '' && value !== undefined ? `value="${esc(value)}"` : '',
  placeholder ? `placeholder="${esc(placeholder)}"` : '',
  aria ? `aria-label="${esc(aria)}"` : '',
  autocomplete ? `autocomplete="${esc(autocomplete)}"` : '',
 ].filter(Boolean).join(' ');
 const submit = submitText ? `<button type="submit" class="linkbtn">${esc(submitText)}</button>` : '';
 return `<${tag} class="filter-query${cls ? ' ' + cls : ''}"${attrs ? ' ' + attrs : ''}>${ic('search')}<input ${inputAttrs}>${submit}${extra}</${tag}>`;
}

function uiDisclosure(title, body, {cls = '', open = false, attrs = ''} = {}) {
 return `<details class="ui-disclosure${cls ? ' ' + cls : ''}"${open ? ' open' : ''}${attrs ? ' ' + attrs : ''}><summary><span>${title}</span>${ic('down')}</summary>${body}</details>`;
}

function uiSurface(body, {cls = '', tag = 'div', attrs = ''} = {}) {
 return `<${tag} class="ui-surface${cls ? ' ' + cls : ''}"${attrs ? ' ' + attrs : ''}>${body}</${tag}>`;
}

function uiBanner(body, {tone = 'info', cls = '', role = 'status', hidden = false, id = '', attrs = ''} = {}) {
 return `<div${id ? ` id="${esc(id)}"` : ''} class="ui-banner is-${esc(tone)}${cls ? ' ' + cls : ''}" role="${esc(role)}"${hidden ? ' hidden' : ''}${attrs ? ' ' + attrs : ''}>${body}</div>`;
}

function uiField(label, control, {hint = '', cls = '', attrs = ''} = {}) {
 return `<label class="field${cls ? ' ' + cls : ''}"${attrs ? ' ' + attrs : ''}>${esc(label)}${control}${hint ? `<small>${esc(hint)}</small>` : ''}</label>`;
}

function uiCheck(name, label, {checked = false, value = '', cls = '', attrs = ''} = {}) {
 return `<label class="check${cls ? ' ' + cls : ''}"><input type="checkbox" name="${esc(name)}"${value !== '' ? ` value="${esc(value)}"` : ''}${checked ? ' checked' : ''}${attrs ? ' ' + attrs : ''}>${esc(label)}</label>`;
}

function uiDialogFooter(actionsHtml, {summary = '', summaryCls = '', cls = ''} = {}) {
 const summaryHtml = summary !== '' || summaryCls
  ? `<p class="footnote ui-dialog-summary${summaryCls ? ' ' + summaryCls : ''}" aria-live="polite">${summary}</p>`
  : '';
 return `<div class="actions ui-dialog-footer${cls ? ' ' + cls : ''}">${summaryHtml}${actionsHtml}</div>`;
}

function uiChoiceList({
 name,
 legend,
 items = [],
 searchable = false,
 selected = [],
 placeholder = '',
 emptyText = '暂无可选项',
 noMatchText = '没有匹配项',
 cls = '',
} = {}) {
 const options = items.map(({id, label: title, detail, keywords = ''}) =>
  `<label class="batch-choice" data-choice="${esc([title, detail, keywords].filter(Boolean).join(' ').toLowerCase())}">
    <input type="checkbox" name="${esc(name)}" value="${esc(id)}"${selected.includes(id) ? ' checked' : ''}>
    <span>${esc(title)}${detail ? `<small>${esc(detail)}</small>` : ''}</span>
   </label>`).join('');
 const search = searchable && items.length ? uiSearch({
  tag: 'label',
  cls: 'batch-search',
  placeholder: placeholder || `搜索${legend}`,
  label: placeholder || `搜索${legend}`,
  autocomplete: 'off',
 }) : '';
 return `<fieldset class="batch-choices${cls ? ' ' + cls : ''}">
  <legend>${esc(legend)}</legend>
  ${search}
  <div class="batch-choices-list">${options}</div>
  <p class="footnote batch-empty" ${items.length ? 'hidden' : ''}>${items.length ? esc(noMatchText) : esc(emptyText)}</p>
 </fieldset>`;
}

function bindUiChoiceSearch(scope) {
 for (const search of scope.querySelectorAll('input[type=search]')) {
  const block = search.closest('fieldset');
  if (!block) continue;
  const rows = [...block.querySelectorAll('[data-choice]')];
  const filter = () => {
   const words = search.value.trim().toLowerCase().split(/\s+/);
   for (const row of rows) row.hidden = !words.every(word => row.dataset.choice.includes(word));
   const emptyNode = block.querySelector('.batch-empty');
   if (emptyNode) emptyNode.hidden = rows.some(row => !row.hidden);
  };
  search.addEventListener('input', e => {
   if (e.isComposing) return;
   filter();
  });
  search.addEventListener('compositionend', filter);
  search.addEventListener('keydown', e => {
   if (e.key === 'Enter' && !e.isComposing) e.preventDefault();
  });
 }
}
