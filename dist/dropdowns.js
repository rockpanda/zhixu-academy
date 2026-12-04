const selectTriggers = new WeakMap();
let selectPopupId = 0;

function focusSelect(field) {
  (selectTriggers.get(field) || field)?.focus({preventScroll: true});
}

function placeDropdownPopup(menu, trigger) {
  const rect = trigger.getBoundingClientRect();
  const width = document.documentElement.clientWidth;
  const height = document.documentElement.clientHeight;
  const gap = 6, edge = 8;
  const below = height - rect.bottom - gap - edge;
  const above = rect.top - gap - edge;
  menu.style.maxHeight = Math.min(280, Math.max(below, above)) + 'px';
  const preferred = trigger.classList.contains('head-filter') ? rect.left : rect.right - menu.offsetWidth;
  const left = Math.max(edge, Math.min(preferred, width - menu.offsetWidth - edge));
  const top = menu.offsetHeight <= below || below >= above ? rect.bottom + gap : rect.top - gap - menu.offsetHeight;
  menu.style.left = left + 'px';
  menu.style.top = Math.max(edge, top) + 'px';
  menu.dataset.positioned = '';
}

function bindSelectMenu(select, trigger, popup) {
  const value = trigger.querySelector('.site-select-value');
  const options = Array.from(select.options, (option, index) => {
    const item = document.createElement('span');
    item.id = popup.id + '-' + index;
    item.className = 'site-select-option';
    item.setAttribute('role', 'option');
    if (option.disabled) item.setAttribute('aria-disabled', 'true');
    item.innerHTML = '<span></span>' + ic('check');
    item.firstElementChild.textContent = option.label;
    return item;
  });
  popup.append(...options);
  const syncValue = () => {
    if (value) value.textContent = select.selectedOptions[0]?.label || '请选择';
    options.forEach((item, index) => item.setAttribute('aria-selected', String(index === select.selectedIndex)));
  };
  syncValue();
  select.addEventListener('change', syncValue);
  if (trigger.classList.contains('site-select-trigger')) {
    select.addEventListener('invalid', event => {
      event.preventDefault();
      trigger.setAttribute('aria-invalid', 'true');
      trigger.focus();
    });
  }
  let active = -1;
  const isOpen = () => popup.matches(':popover-open');
  function highlight(index) {
    options[active]?.removeAttribute('data-highlighted');
    active = index;
    if (!options[index]) return;
    const item = options[index];
    item.dataset.highlighted = '';
    trigger.setAttribute('aria-activedescendant', item.id);
    const top = item.offsetTop, bottom = top + item.offsetHeight;
    if (top < popup.scrollTop) popup.scrollTop = top;
    if (bottom > popup.scrollTop + popup.clientHeight) popup.scrollTop = bottom - popup.clientHeight;
  }
  const enabled = options.map((_, index) => index).filter(index => !select.options[index].disabled);
  function open() {
    if (select.disabled || !enabled.length) return;
    popup.style.minWidth = Math.max(148, trigger.getBoundingClientRect().width) + 'px';
    popup.showPopover({source: trigger});
    placeDropdownPopup(popup, trigger);
    trigger.setAttribute('aria-expanded', 'true');
    highlight(enabled.includes(select.selectedIndex) ? select.selectedIndex : enabled[0]);
  }
  function choose(index) {
    if (!enabled.includes(index)) return;
    popup.hidePopover();
    trigger.focus({preventScroll: true});
    trigger.removeAttribute('aria-invalid');
    if (index === select.selectedIndex) return;
    select.selectedIndex = index;
    select.dispatchEvent(new Event('input', {bubbles: true}));
    select.dispatchEvent(new Event('change', {bubbles: true}));
  }
  trigger.addEventListener('click', event => {
    if (event.target.closest('.site-select-menu')) return;
    trigger.focus({preventScroll: true});
    if (isOpen()) popup.hidePopover();
    else open();
  });
  popup.addEventListener('mousedown', event => event.preventDefault());
  popup.addEventListener('click', event => {
    event.stopPropagation();
    choose(options.indexOf(event.target.closest('[role="option"]')));
  });
  popup.addEventListener('toggle', event => {
    if (event.newState !== 'closed') return;
    trigger.setAttribute('aria-expanded', 'false');
    trigger.removeAttribute('aria-activedescendant');
    delete popup.dataset.positioned;
  });
  trigger.addEventListener('keydown', event => {
    const key = event.key;
    if (key === 'Tab' && isOpen()) return popup.hidePopover();
    if (key === 'Escape' && isOpen()) {
      event.preventDefault();
      event.stopPropagation();
      return popup.hidePopover();
    }
    if (['ArrowDown', 'ArrowUp', 'Home', 'End', 'Enter', ' '].includes(key)) {
      event.preventDefault();
      if (!isOpen()) return open();
      if (key === 'Enter' || key === ' ') return choose(active);
      const position = enabled.indexOf(active);
      if (key === 'Home') return highlight(enabled[0]);
      if (key === 'End') return highlight(enabled.at(-1));
      highlight(enabled[Math.min(enabled.length - 1, Math.max(0, position + (key === 'ArrowDown' ? 1 : -1)))]);
    }
  });
}

function mountHeadFilter(select) {
  const host = select.closest('.head-filter');
  if (!host) return;
  const name = select.getAttribute('aria-label') || '选择选项';
  const id = 'select-options-' + (++selectPopupId);
  const popup = document.createElement('span');
  popup.id = id;
  popup.className = 'dropdown-popup site-select-menu head-filter-menu';
  popup.setAttribute('role', 'listbox');
  popup.setAttribute('popover', 'auto');
  popup.setAttribute('aria-label', name);
  host.setAttribute('role', 'combobox');
  host.setAttribute('aria-haspopup', 'listbox');
  host.setAttribute('aria-controls', id);
  host.setAttribute('aria-expanded', 'false');
  host.setAttribute('aria-label', name);
  host.tabIndex = 0;
  host.append(popup);
  select.tabIndex = -1;
  select.setAttribute('aria-hidden', 'true');
  select.style.pointerEvents = 'none';
  selectTriggers.set(select, host);
  bindSelectMenu(select, host, popup);
}

function mountDropdowns(root) {
  if (typeof HTMLElement.prototype.showPopover !== 'function') return;
  root.querySelectorAll('select').forEach(select => {
    if (select.closest('.head-filter')) {
      if (!selectTriggers.has(select) && !select.multiple && select.size <= 1 &&
          select.options.length && !select.querySelector('optgroup')) mountHeadFilter(select);
      return;
    }
    if (selectTriggers.has(select) || select.multiple || select.size > 1 ||
        !select.options.length || select.querySelector('optgroup')) return;

    const label = select.labels[0]?.cloneNode(true);
    label?.querySelector('select')?.remove();
    const name = select.getAttribute('aria-label') || label?.textContent.trim() || '选择选项';
    const id = 'select-options-' + (++selectPopupId);
    const wrapper = document.createElement('span');
    wrapper.className = 'site-select';
    wrapper.dataset.active = select.dataset.active || 'false';
    wrapper.innerHTML = `<span class="site-select-trigger" role="combobox" aria-haspopup="listbox"
      aria-controls="${id}" aria-expanded="false" tabindex="0">
      ${select.dataset.sortIcon !== undefined ? ic('sort') : ''}<span class="site-select-value"></span>${ic('down')}
    </span><span id="${id}" class="dropdown-popup site-select-menu" role="listbox" popover="auto"></span>`;
    const [trigger, popup] = wrapper.children;
    trigger.setAttribute('aria-label', name);
    popup.setAttribute('aria-label', name);
    if (select.required) trigger.setAttribute('aria-required', 'true');
    if (select.disabled) {
      trigger.setAttribute('aria-disabled', 'true');
      trigger.tabIndex = -1;
    }
    select.after(wrapper);
    select.hidden = true;
    selectTriggers.set(select, trigger);
    bindSelectMenu(select, trigger, popup);
  });
}
