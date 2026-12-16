const selectTriggers = new WeakMap();
const dateTriggers = new WeakMap();
let selectPopupId = 0;

function focusSelect(field) {
  (selectTriggers.get(field) || dateTriggers.get(field) || field)?.focus({preventScroll: true});
}

function placeDropdownPopup(menu, trigger) {
  const rect = trigger.getBoundingClientRect();
  const width = document.documentElement.clientWidth;
  const height = document.documentElement.clientHeight;
  const gap = 6, edge = 8;
  const below = height - rect.bottom - gap - edge;
  const above = rect.top - gap - edge;
  const maxAllowed = menu.classList.contains('site-date-menu') ? 380 : 280;
  menu.style.maxHeight = Math.min(maxAllowed, Math.max(below, above)) + 'px';
  const alignLeft = trigger.classList.contains('head-filter') || menu.classList.contains('site-date-menu');
  const preferred = alignLeft ? rect.left : rect.right - menu.offsetWidth;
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
  let closingOnPointerDown = false;
  trigger.addEventListener('pointerdown', () => {
    closingOnPointerDown = isOpen();
  });
  trigger.addEventListener('click', event => {
    if (event.target.closest('.site-select-menu')) return;
    event.preventDefault();
    event.stopPropagation();
    trigger.focus({preventScroll: true});
    if (closingOnPointerDown) {
      closingOnPointerDown = false;
      if (isOpen()) popup.hidePopover();
      return;
    }
    if (isOpen()) popup.hidePopover();
    else open();
  });
  document.addEventListener('pointerdown', event => {
    if (!isOpen() || !trigger.isConnected) return;
    if (trigger.contains(event.target) || popup.contains(event.target)) return;
    popup.hidePopover();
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
  mountDatePickers(root);
}

function bindDateMenu(input, trigger, popup) {
  const valueNode = trigger.querySelector('.site-date-value');
  const isoUTC = v => new Date(v + 'T00:00:00Z');
  const isoDay = d => d.toISOString().slice(0, 10);
  const addDays = (v, n) => { const d = isoUTC(v); d.setUTCDate(d.getUTCDate() + n); return isoDay(d); };
  const addMonths = (ym, n) => { const d = isoUTC(ym + '-01'); d.setUTCMonth(d.getUTCMonth() + n); return isoDay(d).slice(0, 7); };
  const todayStr = () => (typeof day === 'function' ? day() : isoDay(new Date()));
  const outOfRange = date => Boolean((input.min && date < input.min) || (input.max && date > input.max));
  const isDisabled = () => input.disabled || Boolean(input.closest?.('fieldset:disabled'));
  let viewMonth = (input.value || todayStr()).slice(0, 7);

  const syncValue = () => {
    const val = input.value;
    valueNode.textContent = val || '请选择日期';
    valueNode.classList.toggle('is-placeholder', !val);
    trigger.setAttribute('aria-disabled', String(isDisabled()));
  };
  syncValue();
  input.addEventListener('change', syncValue);
  input.addEventListener('invalid', event => {
    event.preventDefault();
    trigger.setAttribute('aria-invalid', 'true');
    trigger.focus();
  });

  const isOpen = () => popup.matches(':popover-open');
  const draw = () => {
    const first = viewMonth + '-01';
    const start = addDays(first, -((isoUTC(first).getUTCDay() + 6) % 7));
    const heading = `${Number(viewMonth.slice(0, 4))} 年 ${Number(viewMonth.slice(5))} 月`;
    const today = todayStr();
    const current = input.value;
    const cells = Array.from({length: 42}, (_, i) => {
      const date = addDays(start, i);
      const selected = date === current;
      const disabled = outOfRange(date);
      const other = !date.startsWith(viewMonth);
      return `<div class="calendar-cell${selected ? ' calendar-edge' : ''}">
        <button type="button" data-date-act="pick" data-date="${date}" aria-label="${date}"
         aria-pressed="${selected}" ${date === today ? 'aria-current="date"' : ''}
         ${disabled ? 'disabled' : ''} class="${other ? 'calendar-other-month' : ''}">${Number(date.slice(-2))}</button>
      </div>`;
    }).join('');
    const todayDisabled = outOfRange(today);
    popup.innerHTML = `<div class="calendar-content">
      <div class="calendar-heading">
        <button type="button" class="iconbtn" data-date-act="prev" aria-label="上个月">${ic('left')}</button>
        <b>${heading}</b>
        <button type="button" class="iconbtn" data-date-act="next" aria-label="下个月">${ic('chevr')}</button>
      </div>
      <div class="calendar-grid">
        ${Array.from('一二三四五六日', w => `<span class="calendar-weekday" aria-hidden="true">${w}</span>`).join('')}
        ${cells}
      </div>
      <div class="calendar-footer">
        <button type="button" class="linkbtn" data-date-act="today" ${todayDisabled ? 'disabled' : ''}>今天</button>
        ${input.required ? '' : '<button type="button" class="linkbtn" data-date-act="clear">清除</button>'}
      </div>
    </div>`;
  };

  const applyDate = date => {
    if (date && outOfRange(date)) return;
    popup.hidePopover();
    trigger.focus({preventScroll: true});
    trigger.removeAttribute('aria-invalid');
    if (input.value === date) return;
    input.value = date;
    syncValue();
    input.dispatchEvent(new Event('input', {bubbles: true}));
    input.dispatchEvent(new Event('change', {bubbles: true}));
  };

  const open = () => {
    if (isDisabled()) return;
    viewMonth = (input.value || (input.min && input.min > todayStr() ? input.min : todayStr())).slice(0, 7);
    draw();
    popup.showPopover({source: trigger});
    placeDropdownPopup(popup, trigger);
    trigger.setAttribute('aria-expanded', 'true');
  };

  let closingOnPointerDown = false;
  trigger.addEventListener('pointerdown', () => {
    closingOnPointerDown = isOpen();
  });
  trigger.addEventListener('click', event => {
    event.preventDefault();
    event.stopPropagation();
    trigger.focus({preventScroll: true});
    if (closingOnPointerDown) {
      closingOnPointerDown = false;
      if (isOpen()) popup.hidePopover();
      return;
    }
    if (isOpen()) popup.hidePopover();
    else open();
  });
  document.addEventListener('pointerdown', event => {
    if (!isOpen() || !trigger.isConnected) return;
    if (trigger.contains(event.target) || popup.contains(event.target)) return;
    popup.hidePopover();
  });
  popup.addEventListener('mousedown', event => event.preventDefault());
  popup.addEventListener('click', event => {
    event.stopPropagation();
    const btn = event.target.closest('[data-date-act]');
    if (!btn || btn.disabled) return;
    const act = btn.dataset.dateAct;
    if (act === 'prev' || act === 'next') {
      viewMonth = addMonths(viewMonth, act === 'prev' ? -1 : 1);
      draw();
      placeDropdownPopup(popup, trigger);
    } else if (act === 'today') {
      applyDate(todayStr());
    } else if (act === 'clear') {
      applyDate('');
    } else if (act === 'pick') {
      applyDate(btn.dataset.date);
    }
  });
  popup.addEventListener('toggle', event => {
    if (event.newState !== 'closed') return;
    trigger.setAttribute('aria-expanded', 'false');
    delete popup.dataset.positioned;
  });
  trigger.addEventListener('keydown', event => {
    if (event.key === 'Escape' && isOpen()) {
      event.preventDefault();
      event.stopPropagation();
      popup.hidePopover();
    } else if ((event.key === 'Enter' || event.key === ' ' || event.key === 'ArrowDown') && !isOpen()) {
      event.preventDefault();
      open();
    }
  });
}

function mountDatePickers(root) {
  if (typeof HTMLElement.prototype.showPopover !== 'function') return;
  root.querySelectorAll('input[type="date"]').forEach(input => {
    if (dateTriggers.has(input)) return;
    const label = input.labels?.[0]?.cloneNode(true);
    label?.querySelector('input')?.remove();
    const name = input.getAttribute('aria-label') || label?.textContent.trim() || '选择日期';
    const id = 'date-picker-' + (++selectPopupId);
    const wrapper = document.createElement('span');
    wrapper.className = 'site-date';
    wrapper.innerHTML = `<button type="button" class="site-date-trigger" aria-haspopup="dialog"
      aria-controls="${id}" aria-expanded="false">
      <span class="site-date-value"></span>${ic('cal')}
    </button><span id="${id}" class="dropdown-popup site-date-menu" role="dialog" popover="auto"></span>`;
    const [trigger, popup] = wrapper.children;
    trigger.setAttribute('aria-label', name);
    popup.setAttribute('aria-label', name);
    input.after(wrapper);
    input.hidden = true;
    dateTriggers.set(input, trigger);
    bindDateMenu(input, trigger, popup);
  });
}
