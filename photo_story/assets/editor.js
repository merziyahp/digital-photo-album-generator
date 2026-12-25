function createEditor() {
  const batchType = 'application/x-photo-story-batch';
  document.body.classList.add('modern');
  const nav = document.getElementById('chapter-list');
  nav.hidden = false;
  const footer = document.querySelector('footer');
  const saveStatus = document.createElement('span');
  saveStatus.id = 'sstatus';
  saveStatus.setAttribute('role', 'status');
  saveStatus.textContent = 'Saved to this computer';
  footer.prepend(saveStatus);
  const previewLink = document.getElementById('viewsite');
  let unsaved = false;
  previewLink.addEventListener('click', () => {
    if (unsaved) saveStatus.textContent = 'Preview shows the last saved version. Save changes to update it.';
  });
  document.getElementById('save').textContent = 'Save changes';
  document.getElementById('rescan').textContent = 'Check for new photos';
  document.getElementById('sAgree').parentElement.classList.add('s-agree');
  const notice = document.createElement('div');
  notice.id = 'notice';
  notice.setAttribute('role', 'status');
  main.prepend(notice);
  if (DATA.unreadable?.length) {
    const details = document.createElement('details');
    const summary = document.createElement('summary');
    summary.textContent = DATA.unreadable.length + ' files could not be opened';
    details.append(summary);
    const list = document.createElement('ul');
    for (const file of DATA.unreadable) {
      const row = document.createElement('li');
      row.textContent = file;
      list.append(row);
    }
    details.append(list);
    notice.after(details);
  }
  const selected = new Set();
  const page = {};
  const sent = {};
  let active = null;
  let mode = 'picks';
  let selectionMode = false;

  function dirty() {
    unsaved = true;
    saveStatus.textContent = 'Changes waiting to be saved';
    notice.querySelector('button')?.remove();
  }

  function saved() { unsaved = false; saveStatus.textContent = 'Saved to this computer'; }

  function navigation() {
    const label = document.createElement('label');
    label.htmlFor = 'chapter-jump';
    label.textContent = 'Jump to chapter';
    const select = document.createElement('select');
    select.id = label.htmlFor;
    select.add(new Option('Choose chapter', ''));
    for (const event of DATA.events) select.add(new Option(title(event), event.id));
    select.value = active || '';
    select.onchange = () => openEvent(select.value || null, true);
    const focused = nav.contains(document.activeElement);
    nav.replaceChildren(label, select);
    if (focused) select.focus({preventScroll:true});
  }

  function openChapter(eid) {
    if (active && active !== eid) {
      const previous = document.getElementById('ev-' + active);
      previous?.querySelector('.grid').replaceChildren();
      previous?.querySelector('.board').replaceChildren();
      selected.clear();
      selectionMode = false;
      mode = 'picks';
    }
    active = eid;
    navigation();
    if (eid) rerender(eid);
  }

  function setupChapter(section, eid) {
    const row = section.querySelector('.eh');
    const accepts = event => active !== eid && selected.size && event.dataTransfer?.types.includes(batchType);
    row.addEventListener('dragover', event => {
      if (!accepts(event)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'move';
      section.classList.add('drop-chapter');
    });
    row.addEventListener('dragleave', event => {
      if (!(event.relatedTarget instanceof Node) || !row.contains(event.relatedTarget)) {
        section.classList.remove('drop-chapter');
      }
    });
    row.addEventListener('drop', event => {
      section.classList.remove('drop-chapter');
      if (!accepts(event)) return;
      event.preventDefault();
      moveSelected(eid);
    });
    const body = section.querySelector('.body');
    const tabs = document.createElement('div');
    tabs.className = 'segments';
    tabs.setAttribute('aria-label', 'Chapter view');
    for (const [view, label] of [['picks', 'In album'], ['photos', 'All photos'], ['arrange', 'Arrange']]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'segment';
      button.dataset.view = view;
      button.textContent = label;
      button.onclick = () => {
        mode = view;
        selected.clear();
        selectionMode = false;
        rerender(eid);
      };
      tabs.append(button);
    }
    body.prepend(tabs);
    const inclusionHint = document.createElement('p');
    inclusionHint.className = 'hint inclusion-hint';
    inclusionHint.textContent = 'Use + to add a photo to the album. A checkmark means it’s included.';
    const batch = document.createElement('div');
    batch.className = 'batchbar';
    body.querySelector('.photos').prepend(inclusionHint, batch);
    const empty = document.createElement('p');
    empty.className = 'picker-empty';
    body.querySelector('.grid').after(empty);
  }

  function batchControls(eid, bar) {
    const previousDestination = bar.querySelector('select')?.value || '';
    const previousSearch = bar.querySelector('input[type="search"]')?.value || '';
    const destinations = DATA.events.filter(event => event.id !== eid);
    const select = document.createElement('select');
    select.setAttribute('aria-label', 'Move to chapter');
    select.add(new Option('Choose a chapter…', ''));
    for (const event of destinations) select.add(new Option(title(event), event.id));
    select.add(new Option('New chapter…', '@new'));
    select.value = previousDestination;
    const filter = document.createElement('input');
    filter.type = 'search';
    filter.placeholder = 'Find a chapter';
    filter.setAttribute('aria-label', 'Find a destination chapter');
    filter.value = previousSearch;
    filter.oninput = () => {
      const pattern = filter.value.trim().toLocaleLowerCase();
      for (const option of select.options) option.hidden = option.value && option.value !== '@new' &&
        !option.text.toLocaleLowerCase().includes(pattern);
      if (select.selectedOptions[0]?.hidden) {
        select.value = '';
        updateMoveButton(bar);
      }
    };
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.textContent = selectionMode ? 'Cancel move' : 'Move photos';
    toggle.onclick = () => {
      selectionMode = !selectionMode;
      selected.clear();
      rerender(eid);
    };
    const possible = document.createElement('label');
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.checked = !!sent[eid];
    checkbox.onchange = () => { sent[eid] = checkbox.checked; page[eid] = 48; selected.clear(); rerender(eid); };
    possible.append(checkbox, ' Possibly sent later');
    bar.classList.toggle('move-mode', selectionMode);
    bar.replaceChildren(toggle, possible);
    if (!selectionMode) return;
    const instructions = document.createElement('p');
    instructions.className = 'move-instructions';
    instructions.textContent = 'Select the photos to move, then choose a chapter. Photos already in the album stay in it.';
    bar.prepend(instructions);
    const move = document.createElement('button');
    move.className = 'primary move-batch';
    move.type = 'button';
    move.onclick = () => moveSelected(select.value);
    select.onchange = () => updateMoveButton(bar);
    const all = document.createElement('button');
    all.type = 'button';
    all.textContent = 'Select all shown';
    all.onclick = () => {
      document.querySelectorAll('#ev-' + CSS.escape(eid) + ' .grid .t').forEach(tile => selected.add(tile.dataset.id));
      rerender(eid);
    };
    bar.append(all, filter, select, move);
    filter.oninput();
    updateMoveButton(bar);
  }

  function updateMoveButton(bar) {
    const move = bar.querySelector('.move-batch');
    move.textContent = selected.size
      ? 'Move ' + selected.size + (selected.size === 1 ? ' photo' : ' photos')
      : 'Move selected photos';
    move.disabled = !selected.size || !bar.querySelector('select').value;
  }

  function render(eid, section, ids) {
    section.querySelectorAll('.segment').forEach(button =>
      button.setAttribute('aria-pressed', String(mode === button.dataset.view)));
    const arrange = mode === 'arrange';
    for (const selector of ['.bh', '.bcnt', '.board']) section.querySelector(selector).hidden = !arrange;
    section.querySelector('.photos').hidden = arrange;
    const bar = section.querySelector('.batchbar');
    bar.hidden = mode !== 'photos';
    section.querySelector('.inclusion-hint').hidden = bar.hidden || selectionMode;
    if (bar.hidden) bar.replaceChildren();
    else batchControls(eid, bar);
    const matching = mode === 'picks' ? ordered(eid) : ids.filter(id => !sent[eid] || shown(id).whatsapp);
    const limit = page[eid] || 48;
    const more = section.querySelector('.more');
    more.hidden = arrange || matching.length <= limit;
    more.textContent = 'Show 48 more';
    more.onclick = () => { page[eid] = limit + 48; rerender(eid); };
    const empty = section.querySelector('.picker-empty');
    empty.hidden = arrange || matching.length > 0;
    if (mode === 'picks') {
      empty.textContent = 'No photos in the album for this chapter. Use All photos to add some.';
    } else if (sent[eid]) {
      empty.textContent = 'No photos marked as possibly sent later. Clear the filter to see all photos.';
    } else {
      empty.textContent = 'No photos in this chapter.';
    }
    return {photos: arrange ? [] : matching.slice(0, limit), arrange};
  }

  function decorateTile(tile, id, eid) {
    const state = S.sel[id];
    const name = shown(id).id.split('/').pop();
    const previous = tile.onclick;
    tile.onclick = event => {
      if (!selectionMode) return previous(event);
      setSelected(id, !selected.has(id), tile);
    };
    tile.querySelector('.zoom').setAttribute('aria-label', 'Preview ' + name);
    const indicator = tile.querySelector('.chk');
    const star = tile.querySelector('.star');
    if (!selectionMode) {
      const toggle = document.createElement('button');
      toggle.type = 'button';
      toggle.className = 'chk';
      toggle.textContent = state?.on ? '✓' : '+';
      toggle.setAttribute('aria-label', 'Include ' + name + ' in album');
      toggle.setAttribute('aria-pressed', String(!!state?.on));
      toggle.title = state?.on ? 'Remove from album' : 'Add to album';
      toggle.onclick = event => { event.stopPropagation(); previous(event); };
      indicator.replaceWith(toggle);
      star.setAttribute('aria-label', 'Highlight ' + name);
      return;
    }
    indicator.remove();
    star.remove();
    tile.classList.add('move-choice');
    const label = document.createElement('label');
    label.className = 'batch-check';
    label.onclick = event => event.stopPropagation();
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.checked = selected.has(id);
    checkbox.setAttribute('aria-label', 'Select ' + name + ' to move');
    checkbox.onchange = () => setSelected(id, checkbox.checked, tile);
    label.append(checkbox, 'Move');
    tile.append(label);
    tile.classList.toggle('batch-on', checkbox.checked);
    tile.draggable = checkbox.checked;
    tile.ondragstart = ev => {
      if (!selected.has(id)) { ev.preventDefault(); return; }
      ev.dataTransfer.setData(batchType, 'move');
      ev.dataTransfer.effectAllowed = 'move';
    };
    tile.ondragend = () => document.querySelectorAll('.drop-chapter').forEach(section => section.classList.remove('drop-chapter'));

    function setSelected(id, on, tile) {
      if (on) selected.add(id); else selected.delete(id);
      checkbox.checked = on;
      tile.draggable = on;
      tile.classList.toggle('batch-on', on);
      updateMoveButton(document.querySelector('#ev-' + CSS.escape(eid) + ' .batchbar'));
    }
  }

  function moveSelected(target) {
    const from = active;
    if (!APP || !selected.size || !from || target === from) return;
    const before = JSON.parse(JSON.stringify(S));
    let created = null;
    if (target === '@new') {
      const name = prompt('Name the new chapter')?.trim();
      if (!name) return;
      if (name.length > 120) { notice.textContent = 'Use a chapter name under 121 characters.'; return; }
      target = 'chapter-' + crypto.randomUUID();
      created = {id:target, title:name, items:[], texts:[], files:0};
      EV[target] = created;
      DEFAULT_ORDER.splice(Math.max(0, DEFAULT_ORDER.length - 1), 0, created);
      DATA.events.push(created);
      S.newChapters ||= {};
      S.newChapters[target] = name;
    }
    const ids = tilesOf(from).filter(id => selected.has(id));
    const sourcePicks = ordered(from);
    const destinationPicks = ordered(target);
    const movedPicks = sourcePicks.filter(id => selected.has(id));
    const sourceLayout = layoutOf(from, sourcePicks);
    const destinationLayout = layoutOf(target, destinationPicks);
    const left = [], leftAnchors = [], movedText = [], movedAnchors = [];
    const fromAnchors = anchors(from) || [];
    const toAnchors = anchors(target) || [];
    const toText = textsOf(target).slice();
    textsOf(from).forEach((item, i) => {
      if (selected.has(fromAnchors[i])) { movedText.push(item); movedAnchors.push(fromAnchors[i]); }
      else { left.push(item); leftAnchors.push(fromAnchors[i]); }
    });
    if (movedText.length) {
      S.texts[from] = left;
      S.texts[target] = [...toText, ...movedText];
    }
    const dstLines = movedText.length ? [...toText.map((_, i) => toAnchors[i]), ...movedAnchors] : toAnchors;
    S.arr[from] = {order: sourcePicks.filter(id => !selected.has(id)), layout: sourceLayout, lines: leftAnchors.length ? leftAnchors : null};
    S.arr[target] = {order: [...destinationPicks, ...movedPicks],
      layout:{...destinationLayout, ...Object.fromEntries(movedPicks.map(id => [id, sourceLayout[id]]))},
      hero:heroOf(target, destinationPicks, destinationLayout), lines:dstLines.length ? dstLines : null};
    for (const id of ids) if (ORIGIN[id] === target) delete S.moves[id]; else S.moves[id] = target;
    selected.clear();
    selectionMode = false;
    if (created) { build(); openEvent(from, false); } else rerender(from);
    persist();
    notice.textContent = 'Moved ' + ids.length + (ids.length === 1 ? ' photo to ' : ' photos to ') + title(EV[target]) + '.';
    const undo = document.createElement('button');
    undo.type = 'button';
    undo.textContent = 'Undo';
    undo.onclick = () => {
      S = before;
      if (created) {
        delete EV[target];
        DEFAULT_ORDER.splice(DEFAULT_ORDER.indexOf(created), 1);
        DATA.events.splice(DATA.events.indexOf(created), 1);
        build();
        openEvent(from, false);
      } else rerender(from);
      persist();
      notice.textContent = 'Move undone.';
    };
    notice.append(undo);
  }

  function fileMoves() {
    const out = {};
    for (const [id, event] of Object.entries(S.moves)) {
      if (!TILE[id]) continue;
      const picked = shown(id);
      out[picked.id] = event;
      if (S.sel[id]?.role === 'flip') for (const frame of [TILE[id], ...TILE[id].alts]) out[frame.id] = event;
    }
    return out;
  }

  return {dirty, saved, navigation, open:openChapter, setupChapter, render, decorateTile, fileMoves};
}

if (MODERN) editor = createEditor();
