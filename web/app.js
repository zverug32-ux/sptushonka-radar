'use strict';
const $ = id => document.getElementById(id);
const canvas = $('map');
const ctx = canvas.getContext('2d');
const token = new URLSearchParams(location.search).get('token') || '';
const suffix = '?token=' + encodeURIComponent(token);

let mapCatalog = {};
let state = { active: false };
let currentMapKey = '';
let currentMap = null;
let mapImage = null;
let mapImageReady = false;
let mapImageError = '';
let mapObjectUrl = null;
let mapLoadSequence = 0;
let floorMode = 'auto';
let currentFloorId = null;
let floorMergeEnabled = true;
try { const savedMerge = localStorage.getItem('spt-web-radar-floor-merge'); if (savedMerge !== null) floorMergeEnabled = savedMerge === 'true'; } catch {}
let zoom = 1;
let center = [0, 0];
let width = 1, height = 1, dpr = 1;
let hits = [];
let lastOk = 0;
let lastListRender = 0;
let fetching = false;
let listSignature = '';
const fingers = new Map();
let moved = false;
const DEFAULT_COLORS = { player: '#75bdff', bear: '#f08c9b', usec: '#78b9ed', pmc: '#78b9ed', scav: '#a9b8c5', boss: '#b8a4df', bot: '#9db4c5', loot: '#8fc8e8' };
const COLOR_KEYS = ['player', 'bear', 'usec', 'scav', 'boss', 'bot', 'loot'];

function initialLayoutMode() {
  const query = new URLSearchParams(location.search).get('layout');
  if (query === 'desktop' || query === 'mobile') return query;
  try {
    const saved = localStorage.getItem('spt-web-radar-layout');
    if (saved === 'desktop' || saved === 'mobile') return saved;
  } catch {}
  return window.matchMedia('(min-width: 851px)').matches ? 'desktop' : 'mobile';
}
let activeLayout = initialLayoutMode();

function readStoredObject(base, mode = activeLayout) {
  try {
    const scoped = JSON.parse(localStorage.getItem(`${base}:${mode}`) || 'null');
    if (scoped && typeof scoped === 'object' && !Array.isArray(scoped)) return scoped;
  } catch {}
  try {
    const legacy = JSON.parse(localStorage.getItem(base) || 'null');
    if (legacy && typeof legacy === 'object' && !Array.isArray(legacy)) return legacy;
  } catch {}
  return {};
}

function readStoredValue(base, fallback, mode = activeLayout) {
  try {
    const scoped = localStorage.getItem(`${base}:${mode}`);
    if (scoped !== null) return scoped;
  } catch {}
  try {
    const legacy = localStorage.getItem(base);
    if (legacy !== null) return legacy;
  } catch {}
  return fallback;
}

function saveStoredObject(base, value) {
  try { localStorage.setItem(`${base}:${activeLayout}`, JSON.stringify(value)); } catch {}
}

function readSavedColors() {
  const saved = readStoredObject('spt-web-radar-colors');
  return Object.fromEntries(COLOR_KEYS.filter(k => /^#[0-9a-f]{6}$/i.test(saved[k] || '')).map(k => [k, saved[k]]));
}
const colors = { ...DEFAULT_COLORS, ...readSavedColors() };
const itemImageCache = new Map();
function readFavorites() {
  try {
    const value = JSON.parse(localStorage.getItem('spt-web-radar-favorites') || '[]');
    return new Set(Array.isArray(value) ? value.map(String) : []);
  } catch { return new Set(); }
}
const favorites = readFavorites();
let itemCatalog = [];
let catalogReady = false;
let catalogLimit = 60;
const catalogSelections = new Map();
const raidSelections = new Map();

function subcategoryOf(item) {
  return String(item?.subcategory || 'Без подкатегории');
}

function selectedSubcategories(selections, group) {
  return selections.get(group) || new Set();
}

function matchesSubcategory(item, selections, group) {
  const selected = selectedSubcategories(selections, group);
  return selected.size === 0 || selected.has(subcategoryOf(item));
}

// Each category remembers its own selection. No selection means all subcategories.
function renderSubcategories(prefix, group, selections, onChange) {
  const panel = $(prefix + 'Subcategories');
  const options = $(prefix + 'SubcategoryOptions');
  const names = [...new Set(itemCatalog.filter(item => item.group === group).map(subcategoryOf))].sort((a,b) => a.localeCompare(b, 'ru'));
  panel.hidden = group === 'all' || group === 'favorites' || !names.length;
  options.replaceChildren();
  if (panel.hidden) return;
  const selected = selectedSubcategories(selections, group);
  const summary = panel.querySelector('summary');
  const updateSummary = () => { summary.textContent = 'Подкатегории · ' + (selected.size ? selected.size + ' из ' + names.length : 'все'); };
  const reset = document.createElement('button');
  reset.type = 'button';
  reset.className = 'secondary';
  reset.textContent = 'Все / сбросить';
  reset.addEventListener('click', () => {
    selections.delete(group);
    renderSubcategories(prefix, group, selections, onChange);
    onChange();
  });
  options.append(reset);
  for (const name of names) {
    const label = document.createElement('label');
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.checked = selected.has(name);
    checkbox.addEventListener('change', () => {
      if (checkbox.checked) selected.add(name); else selected.delete(name);
      selections.set(group, selected);
      updateSummary();
      onChange();
    });
    label.append(checkbox, document.createTextNode(name));
    options.append(label);
  }
  updateSummary();
}

function renderCatalog(reset = false) {
  $('catalogFavoriteCount').textContent = String(favorites.size);
  if (!catalogReady) return;
  if (reset) catalogLimit = 60;
  const group = $('catalogCategory').value;
  const query = $('catalogSearch').value.toLowerCase().trim();
  const onlyFavorites = $('catalogFavoritesOnly').checked;
  const rows = itemCatalog.filter(item => {
    if (onlyFavorites && !isFavorite(item)) return false;
    if (group !== 'all' && item.group !== group) return false;
    if (!matchesSubcategory(item, catalogSelections, group)) return false;
    const searchText = [item.name, item.shortName, item.fullName, item.id, item.caliberLabel, item.groupLabel, item.subcategory, ...(item.categories || [])].join(' ').toLowerCase();
    return query.split(/\s+/).every(word => searchText.includes(word));
  });
  const list = $('catalogList');
  const scroll = reset ? 0 : list.scrollTop;
  list.replaceChildren();
  $('catalogStatus').textContent = rows.length
    ? 'Найдено: ' + rows.length + ' · показано: ' + Math.min(rows.length, catalogLimit)
    : (itemCatalog.length ? 'Нет подходящих предметов.' : 'Каталог пуст. Запусти SYNC.cmd и перезапусти сервер.');
  for (const item of rows.slice(0, catalogLimit)) {
    const row = document.createElement('div');
    row.className = 'list-row catalog-row';
    const main = document.createElement('div');
    main.className = 'loot-row-main';
    const copy = makeLootCopy(item);
    const category = document.createElement('small');
    category.textContent = [item.groupLabel, subcategoryOf(item)].filter(Boolean).join(' · ');
    copy.append(category);
    main.append(makeItemIcon(item), copy);
    row.append(main, makeFavoriteButton(item));
    list.append(row);
  }
  list.scrollTop = scroll;
  $('catalogMore').hidden = rows.length <= catalogLimit;
}

function refreshRaidSubcategories() {
  renderSubcategories('raid', $('category').value, raidSelections, () => {
    draw();
    renderLists(true);
  });
}

async function loadItemCatalog() {
  $('catalogRetry').hidden = true;
  $('catalogStatus').textContent = 'Загрузка каталога…';
  try {
    const items = await api('/api/items');
    if (!Array.isArray(items)) throw new Error('Неверный формат каталога');
    itemCatalog = items.sort((a,b) => String(a.fullName || a.name || a.id).localeCompare(String(b.fullName || b.name || b.id), 'ru'));
    catalogReady = true;
    renderSubcategories('catalog', $('catalogCategory').value, catalogSelections, () => renderCatalog(true));
    refreshRaidSubcategories();
    renderCatalog(true);
  } catch (error) {
    $('catalogStatus').textContent = 'Каталог не загружен: ' + error.message;
    $('catalogRetry').hidden = false;
  }
}

function initItemCatalog() {
  for (const option of $('category').options) {
    if (option.value !== 'favorites') $('catalogCategory').append(option.cloneNode(true));
  }
  $('catalogSearch').addEventListener('input', () => renderCatalog(true));
  $('catalogFavoritesOnly').addEventListener('change', () => renderCatalog(true));
  $('catalogCategory').addEventListener('change', () => {
    renderSubcategories('catalog', $('catalogCategory').value, catalogSelections, () => renderCatalog(true));
    renderCatalog(true);
  });
  $('category').addEventListener('change', refreshRaidSubcategories);
  $('catalogMore').addEventListener('click', () => { catalogLimit += 60; renderCatalog(); });
  $('catalogRetry').addEventListener('click', loadItemCatalog);
  window.addEventListener('storage', event => {
    if (event.key !== 'spt-web-radar-favorites' && event.key !== null) return;
    favorites.clear();
    for (const id of readFavorites()) favorites.add(id);
    renderCatalog();
    draw();
    renderLists(true);
  });
  renderCatalog();
  loadItemCatalog();
}

function isFavorite(item) {
  return favorites.has(String(item?.id || ''));
}

function toggleFavorite(item) {
  const id = String(item?.id || '');
  if (!id) return;
  if (favorites.has(id)) favorites.delete(id);
  else favorites.add(id);
  try { localStorage.setItem('spt-web-radar-favorites', JSON.stringify([...favorites])); } catch {}
  listSignature = '';
  draw();
  renderLists(true);
  renderCatalog();
  if ($('detail').dataset.itemId === id) setItemDetail((state.loot || []).find(x => String(x.id) === id) || item);
}

function visibleActors() {
  return (state.bots || []).filter(actor => {
    if (actor.kind === 'pmc') return $('players').checked;
    if (actor.kind === 'boss') return $('bosses').checked;
    return $('bots').checked;
  }).sort((a, b) => distance(a) - distance(b));
}

function syncEntityMaster() {
  const ids = ['players', 'bots', 'bosses', 'corpses'];
  const master = $('entitiesMaster');
  const active = ids.filter(id => $(id).checked).length;
  master.checked = active === ids.length;
  master.indeterminate = active > 0 && active < ids.length;
}

function initLayerControls() {
  const ids = ['loot', 'players', 'bots', 'bosses', 'corpses', 'quests', 'exits', 'hideout',
    'directions', 'vertical', 'follow'];
  const entityIds = ['players', 'bots', 'bosses', 'corpses'];
  const saved = readStoredObject('spt-web-radar-layers');

  for (const id of ids) {
    if (typeof saved[id] === 'boolean') $(id).checked = saved[id];
    $(id).addEventListener('change', () => {
      saveStoredObject('spt-web-radar-layers',
        Object.fromEntries(ids.map(key => [key, $(key).checked])));
      syncEntityMaster();
      draw();
      renderLists(true);
      renderQuestList();
    });
  }

  const master = $('entitiesMaster');
  master.addEventListener('change', () => {
    entityIds.forEach(id => { $(id).checked = master.checked; });
    saveStoredObject('spt-web-radar-layers',
      Object.fromEntries(ids.map(key => [key, $(key).checked])));
    draw();
    renderLists(true);
  });
  syncEntityMaster();
}
function updatePriceSliderBounds() {
  const slider = $('price');
  const prices = (state.loot || []).map(item => Number(item.price)).filter(value => Number.isFinite(value) && value > 0);
  const observedMax = prices.length ? Math.max(...prices) : 0;
  const max = Math.max(1000000, Math.ceil(observedMax / 500000) * 500000);
  slider.max = String(max);
  slider.step = '1';
  const input = $('priceInput');
  if (Number(slider.value) > max) slider.value = String(max);
  if (input) {
    input.max = String(max);
    if (Number(input.value) !== Number(slider.value)) input.value = String(Number(slider.value) || 0);
  }
  $('priceValue').textContent = `${Math.round(Number(slider.value) || 0).toLocaleString('ru-RU')} ₽`;
}

async function api(path, options = {}) {
  const response = await fetch(path + suffix, { cache: 'no-store', ...options });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || ('HTTP ' + response.status));
  return data;
}

function worldToMap(x, z) {
  x = Number(x); z = Number(z);
  if (!Number.isFinite(x) || !Number.isFinite(z)) return null;
  if (currentMapKey === 'demo') return [x, z];
  if (!currentMap || !Array.isArray(currentMap.bounds) || !Array.isArray(currentMap.viewBox)) return null;

  const [[xMax, zMin], [xMin, zMax]] = currentMap.bounds;
  const [vx, vy, vw, vh] = currentMap.viewBox;
  const xSpan = xMax - xMin, zSpan = zMax - zMin;
  if (xSpan <= 0 || zSpan <= 0) return null;

  let u, v;
  switch (Number(currentMap.rotation) % 360) {
    case 0:   u = (x - xMin) / xSpan; v = (zMax - z) / zSpan; break;
    case 90:  u = (z - zMin) / zSpan; v = (xMax - x) / xSpan; break;
    case 180: u = (xMax - x) / xSpan; v = (z - zMin) / zSpan; break;
    case 270: u = (zMax - z) / zSpan; v = (x - xMin) / xSpan; break;
    default: return null;
  }
  return [vx + u * vw, vy + v * vh];
}

function directionToMap(dx, dz) {
  dx = Number(dx); dz = Number(dz);
  if (!Number.isFinite(dx) || !Number.isFinite(dz)) return null;
  if (currentMapKey === 'demo') return [dx, dz];
  if (!currentMap || !Array.isArray(currentMap.bounds) || !Array.isArray(currentMap.viewBox)) return null;
  const [[xMax, zMin], [xMin, zMax]] = currentMap.bounds;
  const [, , vw, vh] = currentMap.viewBox;
  const xSpan = xMax - xMin, zSpan = zMax - zMin;
  switch (Number(currentMap.rotation) % 360) {
    case 0:   return [dx * vw / xSpan, -dz * vh / zSpan];
    case 90:  return [dz * vw / zSpan, -dx * vh / xSpan];
    case 180: return [-dx * vw / xSpan, dz * vh / zSpan];
    case 270: return [-dz * vw / zSpan, dx * vh / xSpan];
    default: return null;
  }
}

function resolveFloorId() {
  if (!currentMap) return null;
  const floors = currentMap.floors || [];
  if (!floors.length) return null;
  if (floorMode !== 'auto') return floors.some(f => f.id === floorMode) ? floorMode : (currentMap.defaultFloor || floors[0].id);
  const y = Number(state.player?.y);
  if (Number.isFinite(y)) {
    const found = floors.find(f => f.auto !== false && y >= Number(f.minY ?? -Infinity) && y < Number(f.maxY ?? Infinity));
    if (found) return found.id;
  }
  return currentMap.defaultFloor || floors[0].id;
}

function updateFloorMergeControl(floorId = currentFloorId) {
  const control = $('floorMergeControl');
  const hasBaseLayer = !!currentMap && (currentMap.floors || []).length > 1 &&
    !!currentMap.defaultFloor && !!floorId && floorId !== currentMap.defaultFloor;
  control.hidden = !hasBaseLayer;
  $('floorMerge').checked = floorMergeEnabled;
  $('floorMerge').disabled = !hasBaseLayer;
}

function populateFloorSelect() {
  const select = $('floorSelect');
  select.replaceChildren();
  const floors = currentMap?.floors || [];
  if (!currentMap || floors.length <= 1) {
    $('floorControls').hidden = true;
    return;
  }
  $('floorControls').hidden = false;
  const auto = document.createElement('option');
  auto.value = 'auto'; auto.textContent = 'Авто: по высоте';
  select.append(auto);
  floors.forEach(floor => {
    const option = document.createElement('option');
    option.value = floor.id; option.textContent = floor.label;
    select.append(option);
  });
  select.value = floorMode;
  updateFloorMergeControl(resolveFloorId());
}

function updateAutoFloor() {
  if (!currentMap || floorMode !== 'auto') return;
  const desired = resolveFloorId();
  if (desired && desired !== currentFloorId) {
    updateFloorMergeControl(desired);
    loadMapImage(currentMapKey, desired);
  }
}

function composeFloorLayers(doc, floorIds, floorId, baseFloorId, mergeEnabled) {
  const groups = new Map();
  const allGroups = Array.from(doc.getElementsByTagName('g'));
  for (const id of floorIds) {
    const group = allGroups.find(el => el.getAttribute('id') === id);
    if (!group) continue;
    group.setAttribute('display', 'none');
    groups.set(id, group);
  }

  const activeGroup = groups.get(floorId);
  const baseGroup = groups.get(baseFloorId);
  const mergeActive = !!mergeEnabled && !!baseGroup && !!activeGroup && floorId !== baseFloorId;

  if (mergeActive) {
    // Draw the base floor first at low opacity, then the selected floor fully opaque.
    baseGroup.setAttribute('opacity', '0.32');
    baseGroup.setAttribute('display', 'inline');
    activeGroup.setAttribute('display', 'inline');

    // Some maps list the basement before the ground floor. Keep the underlay behind the active layer.
    if (baseGroup.parentNode && baseGroup.parentNode === activeGroup.parentNode) {
      const siblings = Array.from(baseGroup.parentNode.children);
      if (siblings.indexOf(baseGroup) > siblings.indexOf(activeGroup)) {
        baseGroup.parentNode.insertBefore(baseGroup, activeGroup);
      }
    }
  } else if (activeGroup) {
    activeGroup.setAttribute('display', 'inline');
  }

  return { activeFound: !!activeGroup, mergeActive, groups };
}

function imageSize() {
  if (mapImageReady && currentMap?.viewBox) return [currentMap.viewBox[2], currentMap.viewBox[3]];
  if (mapImageReady && mapImage) return [mapImage.naturalWidth, mapImage.naturalHeight];
  return [600, 500];
}

function view() {
  const [iw, ih] = imageSize();
  const scale = Math.min(width / iw, height / ih) * 0.96 * zoom;
  return {
    scale,
    p: (x, y) => [(x - center[0]) * scale + width / 2, (y - center[1]) * scale + height / 2],
    un: (x, y) => [(x - width / 2) / scale + center[0], (y - height / 2) / scale + center[1]],
  };
}

function setMap(key) {
  if (key === currentMapKey) return;
  currentMapKey = key;
  currentMap = mapCatalog[key] || null;
  zoom = 1;
  mapImage = null;
  mapImageReady = false;
  mapImageError = '';
  currentFloorId = null;
  floorMode = 'auto';
  if (mapObjectUrl) { URL.revokeObjectURL(mapObjectUrl); mapObjectUrl = null; }

  if (key === 'demo') {
    center = [200, 150];
    $('mapLabel').textContent = 'DEMO · тестовые данные';
    $('mapSource').href = 'https://github.com/the-hideout/tarkov-dev/blob/main/src/data/maps.json';
    $('mapSource').textContent = 'демо-режим';
    $('floorControls').hidden = true;
    draw();
    return;
  }

  $('mapLabel').textContent = currentMap?.name || key || 'Unknown map';
  $('mapSource').href = 'https://github.com/the-hideout/tarkov-dev/blob/main/src/data/maps.json';
  $('mapSource').textContent = currentMap ? 'локальный SVG · координаты Tarkov.dev' : 'карта не найдена';
  populateFloorSelect();
  if (currentMap) loadMapImage(key, resolveFloorId());
  else {
    mapImageError = `Нет SVG для локации «${key}».`;
    draw();
  }
}

async function loadMapImage(key, floorId) {
  const sequence = ++mapLoadSequence;
  const keepCenter = mapImageReady && currentMapKey === key;
  const previousCenter = [...center];
  currentFloorId = floorId;
  mapImageReady = false;
  mapImageError = '';
  draw();
  try {
    const response = await fetch(`/map-svg/${encodeURIComponent(key)}${suffix}`, { cache: 'no-store' });
    if (!response.ok) throw new Error(`SVG HTTP ${response.status}`);
    const svgText = await response.text();
    const doc = new DOMParser().parseFromString(svgText, 'image/svg+xml');
    if (doc.querySelector('parsererror')) throw new Error('Файл карты содержит некорректный SVG.');
    const root = doc.documentElement;
    const vb = currentMap?.viewBox || [0, 0, 600, 500];
    root.setAttribute('viewBox', vb.join(' '));
    root.setAttribute('width', String(vb[2]));
    root.setAttribute('height', String(vb[3]));
    root.setAttribute('preserveAspectRatio', 'xMidYMid meet');

    const floorIds = (currentMap?.floors || []).map(f => f.id);
    const composed = composeFloorLayers(
      doc, floorIds, floorId, currentMap?.defaultFloor, floorMergeEnabled
    );
    if (floorIds.length && !composed.activeFound) throw new Error(`В SVG не найден слой ${floorId}.`);
    updateFloorMergeControl(floorId);
    if (sequence !== mapLoadSequence) return;

    const serialized = new XMLSerializer().serializeToString(doc);
    const url = URL.createObjectURL(new Blob([serialized], { type: 'image/svg+xml;charset=utf-8' }));
    const img = new Image();
    mapImage = img;
    img.onload = () => {
      if (sequence !== mapLoadSequence) { URL.revokeObjectURL(url); return; }
      const oldUrl = mapObjectUrl;
      mapObjectUrl = url;
      mapImageReady = true;
      mapImageError = '';
      const playerPoint = state.player ? worldToMap(state.player.x, state.player.z) : null;
      const [mapWidth, mapHeight] = imageSize();
      center = keepCenter ? previousCenter : (playerPoint || [mapWidth / 2, mapHeight / 2]);
      if (oldUrl) URL.revokeObjectURL(oldUrl);
      draw();
    };
    img.onerror = () => {
      if (sequence !== mapLoadSequence) { URL.revokeObjectURL(url); return; }
      URL.revokeObjectURL(url);
      mapImageReady = false;
      mapImageError = `Не удалось отрисовать ${currentMap?.file || key + '.svg'}.`;
      draw();
    };
    img.src = url;
  } catch (error) {
    if (sequence !== mapLoadSequence) return;
    mapImageReady = false;
    mapImageError = error.message || 'Ошибка загрузки SVG карты.';
    draw();
  }
}

function drawBackground(v) {
  const background = ctx.createLinearGradient(0, 0, width, height);
  background.addColorStop(0, '#101a24');
  background.addColorStop(1, '#0b141d');
  ctx.fillStyle = background;
  ctx.fillRect(0, 0, width, height);
  if (mapImageReady && mapImage) {
    const p = v.p(0, 0);
    const [iw, ih] = imageSize();
    const q = v.p(iw, ih);
    ctx.drawImage(mapImage, p[0], p[1], q[0] - p[0], q[1] - p[1]);
  }
}

function distance(a) {
  if (!state.player) return Infinity;
  return Math.hypot(a.x - state.player.x, a.z - state.player.z);
}

function verticalDelta(a) {
  const itemY = Number(a?.y);
  const playerY = Number(state.player?.y);
  if (!Number.isFinite(itemY) || !Number.isFinite(playerY)) return 0;
  return itemY - playerY;
}

function verticalArrow(delta) {
  return delta > 1.25 ? '↑' : delta < -1.25 ? '↓' : '';
}

function verticalLevelText(delta) {
  return delta > 1.25 ? `выше на ${delta.toFixed(1)} м`
    : delta < -1.25 ? `ниже на ${Math.abs(delta).toFixed(1)} м`
    : 'на одном уровне';
}

function drawVerticalBadge(delta, markerRadius) {
  if (!$('vertical').checked || !Number.isFinite(delta) || Math.abs(delta) <= 1.25) return;

  // A bold arrow now fills almost the entire marker instead of sitting in a tiny badge.
  const up = delta > 1.25;
  const color = up ? '#8bd2ff' : '#ffd27a';
  const r = Math.max(5.5, markerRadius * 0.92);
  const direction = up ? 1 : -1;
  const halfHead = r * 0.82;
  const halfShaft = r * 0.31;
  const tip = -r * 0.88 * direction;
  const shoulder = -r * 0.12 * direction;
  const tail = r * 0.86 * direction;

  ctx.save();
  ctx.beginPath();
  ctx.moveTo(0, tip);
  ctx.lineTo(halfHead, shoulder);
  ctx.lineTo(halfShaft, shoulder);
  ctx.lineTo(halfShaft, tail);
  ctx.lineTo(-halfShaft, tail);
  ctx.lineTo(-halfShaft, shoulder);
  ctx.lineTo(-halfHead, shoulder);
  ctx.closePath();
  ctx.lineJoin = 'round';
  ctx.shadowColor = '#02070b';
  ctx.shadowBlur = 2.5;
  ctx.lineWidth = Math.max(2, r * 0.23);
  ctx.strokeStyle = '#06111a';
  ctx.stroke();
  ctx.fillStyle = color;
  ctx.fill();
  ctx.shadowBlur = 0;
  ctx.lineWidth = Math.max(0.65, r * 0.055);
  ctx.strokeStyle = '#f3f8fb';
  ctx.stroke();
  ctx.restore();
}

function filteredLoot() {
  if (!$('loot').checked) return [];
  const query = $('search').value.toLowerCase().trim();
  const minPrice = Math.max(0, Number($('price').value) || 0);
  const category = $('category').value;
  const rows = (state.loot || []).filter(item => {
    const text = `${item.name || ''} ${item.shortName || ''} ${item.fullName || ''} ${item.caliberLabel || ''} ${item.caliber || ''} ${item.category || ''} ${(item.categories || []).join(' ')} ${item.id || ''} ${(item.types || []).join(' ')}`.toLowerCase();
    if (query && !text.includes(query)) return false;
    if (category === 'favorites' && !isFavorite(item)) return false;
    if (category !== 'all' && category !== 'favorites' && item.group !== category) return false;
    if (!matchesSubcategory(item, raidSelections, category)) return false;
    if (item.price == null) return minPrice === 0;
    return Number(item.price) >= minPrice;
  });
  const sort = $('sort').value;
  if (sort === 'price-asc') rows.sort((a, b) => (a.price ?? Infinity) - (b.price ?? Infinity));
  else if (sort === 'distance') rows.sort((a, b) => distance(a) - distance(b));
  else rows.sort((a, b) => (b.price ?? -1) - (a.price ?? -1));
  return rows;
}

function mapPoint(a) {
  return worldToMap(a.x, a.z);
}

function actorColor(actor) {
  if (!actor || actor.kind === 'player') return colors.player;
  const side = String(actor.side || '').toLowerCase();
  if (side.includes('bear')) return colors.bear;
  if (side.includes('usec')) return colors.usec;
  if (actor.kind === 'pmc') return colors.pmc;
  return colors[actor.kind] || colors.bot;
}

const BOSS_MARKS = [
  { keys: ['birdeye', 'bird eye'], label: 'BE', color: '#b7d7e8', title: 'Birdeye' },
  { keys: ['bigpipe', 'big pipe'], label: 'BP', color: '#d49a6a', title: 'Big Pipe' },
  { keys: ['knight', 'deathknight'], label: 'KN', color: '#aeb8c7', title: 'Knight' },
  { keys: ['killa'], label: 'K', color: '#e8c85e', title: 'Killa' },
  { keys: ['tagilla'], label: 'T', color: '#df765d', title: 'Tagilla' },
  { keys: ['reshala'], label: 'R', color: '#d8b36c', title: 'Reshala' },
  { keys: ['shturman'], label: 'S', color: '#91b7d9', title: 'Shturman' },
  { keys: ['sanitar'], label: 'SA', color: '#81c5b5', title: 'Sanitar' },
  { keys: ['glukhar'], label: 'G', color: '#c4a0d9', title: 'Glukhar' },
  { keys: ['kolontay'], label: 'KO', color: '#b5a2d8', title: 'Kolontay' },
  { keys: ['kaban'], label: 'KB', color: '#d4a47b', title: 'Kaban' },
  { keys: ['partisan'], label: 'P', color: '#9ebd88', title: 'Partisan' },
  { keys: ['zryachiy', 'zyryachiy'], label: 'Z', color: '#87c8d5', title: 'Zryachiy' },
  { keys: ['cultistpriest', 'sectantpriest', 'priest'], label: 'CP', color: '#b5a3c8', title: 'Cultist Priest' },
  { keys: ['cultist', 'sectant'], label: 'C', color: '#9a91b5', title: 'Cultist' },
  { keys: ['raider'], label: 'RA', color: '#c4a37b', title: 'Raider' },
];

function bossDescriptor(actor) {
  if (!actor || String(actor.kind || '').toLowerCase() !== 'boss') return null;
  const source = `${actor.role || ''} ${actor.name || ''}`.toLowerCase().replace(/[_-]+/g, ' ');
  const compact = source.replace(/[^a-z0-9]/g, '');
  return BOSS_MARKS.find(mark => mark.keys.some(key => {
    const normalized = key.replace(/[^a-z0-9]/g, '');
    return compact.includes(normalized);
  })) || { label: 'B', color: colors.boss, title: actor.name || 'Boss' };
}

function isAmmoItem(item) {
  return item?.group === 'ammo' || (item?.types || []).some(type => String(type).toLowerCase() === 'ammo');
}

function itemPrimaryName(item) {
  return String(item?.shortName || item?.name || item?.id || 'Предмет').trim();
}

function itemSecondaryName(item) {
  if (isAmmoItem(item) && item?.caliberLabel) return String(item.caliberLabel);
  const fullName = String(item?.fullName || '').trim();
  const primary = itemPrimaryName(item);
  if (fullName && fullName.toLowerCase() !== primary.toLowerCase()) return fullName;
  return String(item?.groupLabel || item?.group || '').trim();
}

function makeLootCopy(item) {
  const copy = document.createElement('span');
  copy.className = 'loot-copy';
  const primary = document.createElement('span');
  primary.className = 'loot-primary';
  primary.textContent = itemPrimaryName(item);
  const secondaryText = itemSecondaryName(item);
  copy.append(primary);
  if (secondaryText) {
    const secondary = document.createElement('span');
    secondary.className = isAmmoItem(item) && item.caliberLabel ? 'loot-secondary loot-caliber' : 'loot-secondary';
    secondary.textContent = secondaryText;
    copy.append(secondary);
  }
  return copy;
}

function makeBossBadge(actor) {
  const boss = bossDescriptor(actor);
  if (!boss) return null;
  const badge = document.createElement('span');
  badge.className = 'boss-badge';
  badge.textContent = boss.label;
  badge.style.setProperty('--boss-accent', boss.color);
  badge.title = boss.title;
  return badge;
}

function drawLootLabel(item, markerX, markerY) {
  if (zoom < 0.72) return;
  const primary = itemPrimaryName(item);
  if (!primary) return;

  const fontSize = Number($('lootTextSize')?.value) || 10;
  ctx.save();
  ctx.font = `600 ${fontSize}px system-ui`;
  const maxChars = Math.max(12, Math.floor(250 / (fontSize * 0.58)));
  const displayName = primary.length > maxChars ? primary.slice(0, maxChars - 1) + '…' : primary;
  const labelWidth = Math.min(260, Math.ceil(ctx.measureText(displayName).width + fontSize * 1.5));
  const labelHeight = Math.ceil(fontSize + 9);
  const x = markerX + 10 + labelWidth <= width - 3 ? 10 : -labelWidth - 10;
  const y = -labelHeight / 2;
  const top = markerY + y;
  if (top < 3 || top + labelHeight > height - 3) {
    ctx.restore();
    return;
  }

  const accent = isFavorite(item) ? '#63d7ff'
    : item.hideoutRequired && $('hideout').checked ? '#58d8e8'
    : item.questRequired && $('quests').checked ? '#b9a7e4' : '#89bddb';
  ctx.fillStyle = 'rgba(7, 15, 23, .92)';
  ctx.strokeStyle = accent;
  ctx.lineWidth = 0.9;
  ctx.beginPath();
  ctx.roundRect(x, y, labelWidth, labelHeight, 5);
  ctx.fill();
  ctx.stroke();
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.font = `600 ${fontSize}px system-ui`;
  ctx.fillStyle = isFavorite(item) || (item.hideoutRequired && $('hideout').checked) ? '#bcefff' : '#e8f1f6';
  ctx.fillText(displayName, x + Math.ceil(fontSize * 0.7), y + labelHeight / 2);
  ctx.restore();
}

function itemImageFor(item) {
  const id = String(item?.id || '');
  if (!id) return null;
  if (itemImageCache.has(id)) return itemImageCache.get(id);
  const img = new Image();
  itemImageCache.set(id, img);
  img.onload = () => draw();
  img.onerror = () => { itemImageCache.set(id, null); };
  img.src = `/api/item-icon/${encodeURIComponent(id)}${suffix}`;
  return img;
}

function makeItemIcon(item) {
  const wrap = document.createElement('span');
  wrap.className = 'item-icon-wrap' + (item.hideoutRequired && $('hideout').checked ? ' hideout-needed' : '');
  const fallback = document.createElement('span');
  fallback.className = 'item-icon-fallback';
  fallback.textContent = '◇';
  wrap.append(fallback);
  const img = document.createElement('img');
  img.className = 'item-icon';
  img.alt = '';
  img.loading = 'lazy';
  img.decoding = 'async';
  img.src = `/api/item-icon/${encodeURIComponent(String(item.id || ''))}${suffix}`;
  img.onload = () => { fallback.hidden = true; };
  img.onerror = () => { img.remove(); };
  wrap.append(img);
  return wrap;
}

function makeFavoriteButton(item, detail = false) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = detail ? 'favorite-button detail-favorite' : 'favorite-button';
  button.textContent = isFavorite(item) ? '★' : '☆';
  button.title = isFavorite(item) ? 'Убрать из избранного' : 'Добавить в избранное';
  button.setAttribute('aria-label', button.title);
  button.setAttribute('aria-pressed', String(isFavorite(item)));
  button.addEventListener('click', event => {
    event.stopPropagation();
    toggleFavorite(item);
  });
  return button;
}

function setItemDetail(item) {
  const detail = $('detail');
  detail.replaceChildren();
  detail.dataset.itemId = String(item.id || '');

  const icon = document.createElement('img');
  icon.className = 'detail-icon';
  icon.alt = '';
  icon.src = `/api/item-icon/${encodeURIComponent(String(item.id || ''))}${suffix}`;
  icon.onerror = () => icon.remove();

  const wrapper = document.createElement('div');
  wrapper.className = 'detail-copy';
  const heading = document.createElement('div');
  const primary = itemPrimaryName(item);
  const secondary = itemSecondaryName(item);
  const unitPrice = item.price == null ? 'цена неизвестна' : `${Math.round(item.price).toLocaleString('ru-RU')} ₽/шт.`;
  const count = Number(item.count || 1);
  const total = item.price == null ? '' : ` · за стек ${Math.round(item.price * count).toLocaleString('ru-RU')} ₽`;
  heading.textContent = `${primary}${secondary ? ` · ${secondary}` : ''} · ${unitPrice}${total} · ${Math.round(distance(item))} м`;
  wrapper.append(heading);

  if (state.player && Number.isFinite(Number(state.player.y)) && Number.isFinite(Number(item.y))) {
    const level = document.createElement('div');
    const delta = verticalDelta(item);
    level.className = 'loot-level-detail';
    level.textContent = `По высоте: ${verticalLevelText(delta)}`;
    wrapper.append(level);
  }
  if (item.hideoutRequired) {
    const line = document.createElement('div');
    line.className = 'hideout-detail';
    line.textContent = `Нужно для Hideout: ${(item.hideoutRequirements || []).map(x => `${x.station} ур. ${x.level} ×${x.count}`).join(', ')}`;
    wrapper.append(line);
  }
  if (item.questRequired) {
    const line = document.createElement('div');
    line.className = 'quest-detail';
    line.textContent = `Квестовый предмет: ${(item.questNames || []).join(', ')}`;
    wrapper.append(line);
  }

  const prices = document.createElement('div');
  prices.className = 'price-lines';
  const addPrice = (label, value) => {
    if (value == null || !Number.isFinite(Number(value)) || Number(value) <= 0) return;
    const line = document.createElement('span');
    line.className = 'price-line';
    line.textContent = `${label}: ${Math.round(Number(value)).toLocaleString('ru-RU')} ₽`;
    prices.append(line);
  };
  addPrice('Барахолка', item.marketPrice);
  for (const offer of (item.traderPrices || [])) addPrice(offer.trader || offer.source, offer.priceRUB);
  if (!prices.childElementCount && item.basePrice) addPrice('Базовая цена', item.basePrice);
  if (prices.childElementCount) wrapper.append(prices);

  detail.append(icon, wrapper, makeFavoriteButton(item, true));
}

function renderLists(force = false) {
  if (!state.active) return;
  const loot = $('loot').checked ? filteredLoot() : [];
  const bots = visibleActors();
  const corpses = $('corpses').checked ? (state.corpses || []) : [];
  const signature = JSON.stringify([
    loot.slice(0, 18).map(x => [x.id, x.price, x.priceSource, x.marketPrice, x.bestTraderPrice, x.count, x.group, x.shortName, x.fullName, x.caliberLabel, x.y, x.hideoutRequired, isFavorite(x)]),
    bots.slice(0, 8).map(x => [x.name, x.x, x.z, x.y, x.kind]),
    corpses.slice(0, 12).map(x => [x.profileId, x.name, x.ownerKind, x.x, x.y, x.z]),
    (state.questObjectives || []).map(x => [x.taskId, x.id, x.description, (x.zones || []).length, (x.possibleLocations || []).length]),
    Number(state.player?.y), $('vertical').checked,
    $('category').value, $('search').value, $('price').value, $('sort').value,
    $('loot').checked, $('players').checked, $('bots').checked, $('bosses').checked, $('corpses').checked,
    $('lootDisplayMode').value,
    [...favorites].sort(),
  ]);
  if (!force && signature === listSignature) return;
  listSignature = signature;
  $('lootCount').textContent = String(loot.length);
  $('botCount').textContent = String(bots.length);
  $('corpseCount').textContent = $('corpses').checked ? String(corpses.length) : 'выкл.';

  const lootList = $('lootList'); lootList.replaceChildren();
  if (!loot.length) {
    const empty = document.createElement('div'); empty.className = 'empty';
    empty.textContent = !$('loot').checked ? 'Лут отключён настройками.'
      : $('category').value === 'favorites' ? 'Избранных предметов пока нет.'
      : 'В этой категории сейчас нет предметов.';
    lootList.append(empty);
  } else {
    loot.slice(0, 18).forEach(item => {
      const row = document.createElement('div');
      row.className = 'list-row loot-list-row' +
        (item.hideoutRequired && $('hideout').checked ? ' hideout-row' : '') +
        (item.questRequired && $('quests').checked ? ' quest-item-row' : '');
      const main = document.createElement('div'); main.className = 'loot-row-main';
      main.append(makeItemIcon(item));
      main.append(makeLootCopy(item));
      const levelDelta = verticalDelta(item);
      const levelArrow = $('vertical').checked ? verticalArrow(levelDelta) : '';
      if (levelArrow) {
        const levelMark = document.createElement('span');
        levelMark.className = `loot-level-arrow ${levelDelta > 1.25 ? 'bot-arrow-up' : 'bot-arrow-down'}`;
        levelMark.textContent = levelArrow;
        levelMark.title = verticalLevelText(levelDelta);
        main.append(levelMark);
      }
      const meta = document.createElement('div'); meta.className = 'item-meta';
      const priceText = document.createElement('span'); priceText.className = 'item-meta-price';
      priceText.textContent = item.price == null ? '—' : Math.round(item.price).toLocaleString('ru-RU') + ' ₽';
      const sourceText = document.createElement('span'); sourceText.className = 'item-meta-source';
      sourceText.textContent = item.priceSource || '';
      meta.append(priceText, sourceText);
      row.append(main, meta, makeFavoriteButton(item));
      row.addEventListener('click', () => {
        const point = worldToMap(item.x, item.z);
        if (point) { center = point; zoom = Math.max(zoom, 1.8); draw(); }
        setItemDetail(item);
      });
      lootList.append(row);
    });
  }

  const botList = $('botList'); botList.replaceChildren();
  if (!bots.length) {
    const empty = document.createElement('div'); empty.className = 'empty';
    empty.textContent = (state.bots || []).length ? 'Игроки и сущности скрыты настройками.' : 'Ботов пока нет.';
    botList.append(empty);
  } else {
    bots.slice(0, 8).forEach(bot => {
      const row = document.createElement('div'); row.className = 'list-row';
      const main = document.createElement('div'); main.className = 'bot-row-main';
      const badge = makeBossBadge(bot);
      if (badge) main.append(badge);
      const name = document.createElement('span'); name.className = 'item-name';
      const dY = verticalDelta(bot);
      const glyph = $('vertical').checked ? verticalArrow(dY) : '';
      const arrow = glyph ? ` ${glyph}` : '';
      name.textContent = `${bot.name || bot.kind || 'Bot'}${arrow}`;
      if (arrow) name.className += dY > 0 ? ' bot-arrow-up' : ' bot-arrow-down';
      main.append(name);
      const meta = document.createElement('span'); meta.className = 'item-meta';
      meta.textContent = `${Math.round(distance(bot))} м`;
      row.append(main, meta);
      row.addEventListener('click', () => {
        const point = worldToMap(bot.x, bot.z);
        if (point) { center = point; zoom = Math.max(zoom, 1.8); draw(); }
        setDetail(`${bot.kind || 'bot'} · ${bot.name || ''} · ${Math.round(distance(bot))} м · ${verticalLevelText(dY)} · направление: ${bot.directionSource || 'нет данных'}`);
      });
      botList.append(row);
    });
  }

  const corpseList = $('corpseList'); corpseList.replaceChildren();
  if (!$('corpses').checked) {
    const empty = document.createElement('div'); empty.className = 'empty';
    empty.textContent = 'Отображение трупов отключено.';
    corpseList.append(empty);
  } else if (!corpses.length) {
    const empty = document.createElement('div'); empty.className = 'empty';
    empty.textContent = state.corpseStatus || 'Трупов пока не обнаружено.';
    corpseList.append(empty);
  } else {
    corpses.slice(0, 12).forEach(corpse => {
      const row = document.createElement('div'); row.className = 'list-row corpse-row';
      const main = document.createElement('div'); main.className = 'corpse-row-main';
      const marker = document.createElement('span');
      marker.className = 'corpse-list-marker';
      marker.style.setProperty('--corpse-accent', corpseColor(corpse));
      marker.textContent = '☠';
      marker.setAttribute('aria-label', 'Труп');
      const name = document.createElement('span'); name.className = 'item-name';
      name.textContent = `${corpseOwnerLabel(corpse)} · ${corpse.name || 'Неизвестно'}`;
      main.append(marker, name);
      const meta = document.createElement('span'); meta.className = 'item-meta';
      meta.textContent = `${Math.round(distance(corpse))} м`;
      row.append(main, meta);
      row.addEventListener('click', () => {
        const point = worldToMap(corpse.x, corpse.z);
        if (point) { center = point; zoom = Math.max(zoom, 1.8); draw(); }
        setDetail(`Труп · ${corpseOwnerLabel(corpse)} · ${corpse.name || 'Имя неизвестно'} · ${corpse.side || 'сторона неизвестна'} · ${Math.round(distance(corpse))} м · ${verticalLevelText(verticalDelta(corpse))}`);
      });
      corpseList.append(row);
    });
  }

  renderQuestList();
}

function applySavedSidebarState() {
  const saved = readStoredObject('spt-web-radar-sidebar');
  const width = Number(saved.width);
  const height = Number(saved.height);
  if (Number.isFinite(width)) {
    const safeWidth = Math.max(250, Math.min(560, width));
    document.documentElement.style.setProperty('--sidebar-width', `${safeWidth}px`);
  } else {
    document.documentElement.style.setProperty('--sidebar-width', '350px');
  }
  const sidebar = $('sidebar');
  if (activeLayout === 'mobile') {
    if (Number.isFinite(height)) {
      sidebar.style.height = `${Math.max(150, Math.min(window.innerHeight * 0.78, height))}px`;
      sidebar.style.maxHeight = '78dvh';
    } else {
      sidebar.style.height = '';
      sidebar.style.maxHeight = '43dvh';
    }
  } else {
    sidebar.style.height = '';
    sidebar.style.maxHeight = '';
  }
  const collapsed = saved.collapsed === true;
  document.body.classList.toggle('sidebar-collapsed', collapsed);
  const button = $('sidebarToggle');
  button.setAttribute('aria-expanded', String(!collapsed));
  button.textContent = collapsed ? '☰ Панель' : '‹ Панель';
  button.title = collapsed ? 'Показать панель' : 'Скрыть панель';
}

function initSidebarControls() {
  const button = $('sidebarToggle');
  button.addEventListener('click', () => {
    const collapsed = !document.body.classList.contains('sidebar-collapsed');
    document.body.classList.toggle('sidebar-collapsed', collapsed);
    button.setAttribute('aria-expanded', String(!collapsed));
    button.textContent = collapsed ? '☰ Панель' : '‹ Панель';
    button.title = collapsed ? 'Показать панель' : 'Скрыть панель';
    const saved = readStoredObject('spt-web-radar-sidebar');
    saved.collapsed = collapsed;
    saveStoredObject('spt-web-radar-sidebar', saved);
    requestAnimationFrame(resize);
  });

  const handle = $('sidebarResizeHandle');
  const sidebar = $('sidebar');
  let dragging = false;
  let pointerId = null;
  let nextSize = 0;

  const onMove = event => {
    if (!dragging || (pointerId !== null && event.pointerId !== pointerId)) return;
    if (activeLayout === 'desktop') {
      nextSize = Math.max(250, Math.min(560, event.clientX - $('workspace').getBoundingClientRect().left));
      document.documentElement.style.setProperty('--sidebar-width', `${nextSize}px`);
    } else {
      nextSize = Math.max(150, Math.min(window.innerHeight * 0.78, window.innerHeight - event.clientY));
      sidebar.style.height = `${nextSize}px`;
      sidebar.style.maxHeight = '78dvh';
    }
    requestAnimationFrame(resize);
    event.preventDefault();
  };
  const stop = event => {
    if (!dragging) return;
    if (pointerId !== null && event.pointerId !== undefined && event.pointerId !== pointerId) return;
    dragging = false;
    document.body.classList.remove('resizing-sidebar');
    const saved = readStoredObject('spt-web-radar-sidebar');
    if (activeLayout === 'desktop') saved.width = nextSize;
    else saved.height = nextSize;
    saveStoredObject('spt-web-radar-sidebar', saved);
    pointerId = null;
    window.removeEventListener('pointermove', onMove);
    window.removeEventListener('pointerup', stop);
    window.removeEventListener('pointercancel', stop);
    requestAnimationFrame(resize);
  };

  handle.addEventListener('pointerdown', event => {
    if (document.body.classList.contains('sidebar-collapsed')) return;
    dragging = true;
    pointerId = event.pointerId;
    nextSize = activeLayout === 'desktop'
      ? sidebar.getBoundingClientRect().width
      : sidebar.getBoundingClientRect().height;
    document.body.classList.add('resizing-sidebar');
    try { handle.setPointerCapture(event.pointerId); } catch {}
    window.addEventListener('pointermove', onMove, { passive: false });
    window.addEventListener('pointerup', stop);
    window.addEventListener('pointercancel', stop);
    event.preventDefault();
  });
  handle.addEventListener('keydown', event => {
    const direction = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1
      : event.key === 'ArrowLeft' || event.key === 'ArrowUp' ? -1 : 0;
    if (!direction) return;
    const saved = readStoredObject('spt-web-radar-sidebar');
    if (activeLayout === 'desktop') {
      saved.width = Math.max(250, Math.min(560, Number(saved.width || sidebar.getBoundingClientRect().width) + direction * 12));
    } else {
      saved.height = Math.max(150, Math.min(window.innerHeight * 0.78, Number(saved.height || sidebar.getBoundingClientRect().height) + direction * 12));
    }
    saveStoredObject('spt-web-radar-sidebar', saved);
    applySavedSidebarState();
    requestAnimationFrame(resize);
    event.preventDefault();
  });
}

function initCollapsiblePanels() {
  const panels = ['lootPanel', 'botPanel', 'corpsePanel', 'questPanel'];
  for (const id of panels) {
    const panel = $(id);
    const key = `spt-web-radar-panel:${id}`;
    try {
      const saved = localStorage.getItem(key);
      if (saved !== null) panel.open = saved === 'true';
    } catch {}
    panel.addEventListener('toggle', () => {
      try { localStorage.setItem(key, String(panel.open)); } catch {}
    });
  }
  const groups = [...document.querySelectorAll('.layer-group')];
  groups.forEach((group, index) => {
    const key = `spt-web-radar-layer-group:${index}`;
    try {
      const saved = localStorage.getItem(key);
      if (saved !== null) group.open = saved === 'true';
    } catch {}
    group.addEventListener('toggle', () => {
      try { localStorage.setItem(key, String(group.open)); } catch {}
    });
  });
}

function applyLayout(mode, persist = true) {
  const selected = mode === 'desktop' ? 'desktop' : 'mobile';
  const changed = selected !== activeLayout;
  activeLayout = selected;
  document.body.classList.toggle('layout-desktop', selected === 'desktop');
  document.body.classList.toggle('layout-mobile', selected === 'mobile');
  $('desktopMode').setAttribute('aria-pressed', String(selected === 'desktop'));
  $('mobileMode').setAttribute('aria-pressed', String(selected === 'mobile'));
  $('sidebarResizeHandle').setAttribute('aria-orientation', selected === 'desktop' ? 'vertical' : 'horizontal');
  if (changed) {
    loadLayoutPreferences();
    applySavedSidebarState();
    listSignature = '';
    updatePriceSliderBounds();
    draw();
    renderLists(true);
  }
  if (persist) {
    try { localStorage.setItem('spt-web-radar-layout', selected); } catch {}
    try {
      const url = new URL(location.href);
      url.searchParams.set('layout', selected);
      history.replaceState(null, '', url);
    } catch {}
  }
  requestAnimationFrame(resize);
}

function loadLayoutPreferences() {
  const savedColors = readStoredObject('spt-web-radar-colors');
  Object.assign(colors, DEFAULT_COLORS);
  for (const key of COLOR_KEYS) {
    if (/^#[0-9a-f]{6}$/i.test(savedColors[key] || '')) colors[key] = savedColors[key];
    const input = $(`color-${key}`);
    if (input) input.value = colors[key];
  }

  const layerDefaults = {
    loot: true, players: true, bots: true, bosses: true, corpses: true,
    quests: true, exits: true, hideout: true, directions: true, vertical: true, follow: true
  };
  const layers = readStoredObject('spt-web-radar-layers');
  for (const [id, defaultValue] of Object.entries(layerDefaults)) {
    $(id).checked = typeof layers[id] === 'boolean' ? layers[id] : defaultValue;
  }

  const visuals = readStoredObject('spt-web-radar-visuals');
  const defaults = { playerSize: 11, entitySize: 10, lootSize: 9, nameSize: 11, lootTextSize: 10 };
  const limits = { playerSize: [6, 20], entitySize: [5, 20], lootSize: [5, 20], nameSize: [8, 18], lootTextSize: [7, 20] };
  for (const [id, [min, max]] of Object.entries(limits)) {
    const value = Number.isFinite(Number(visuals[id])) ? Number(visuals[id]) : defaults[id];
    $(id).value = String(Math.max(min, Math.min(max, value)));
  }
  $('showNames').checked = typeof visuals.showNames === 'boolean' ? visuals.showNames : true;
  syncEntityMaster();

  const lootMode = readStoredValue('spt-web-radar-loot-mode', 'icons');
  $('lootDisplayMode').value = lootMode === 'dots' ? 'dots' : 'icons';
}

function initLootDisplayMode() {
  $('lootDisplayMode').value = readStoredValue('spt-web-radar-loot-mode', 'icons') === 'dots' ? 'dots' : 'icons';
  $('lootDisplayMode').addEventListener('change', () => {
    try { localStorage.setItem(`spt-web-radar-loot-mode:${activeLayout}`, $('lootDisplayMode').value); } catch {}
    draw();
    renderLists(true);
  });
}

function initLayout() {
  const query = new URLSearchParams(location.search).get('layout');
  let saved = '';
  try { saved = localStorage.getItem('spt-web-radar-layout') || ''; } catch {}
  const mode = ['desktop', 'mobile'].includes(query) ? query
    : ['desktop', 'mobile'].includes(saved) ? saved
    : (window.matchMedia('(min-width: 851px)').matches ? 'desktop' : 'mobile');
  applyLayout(mode, false);
  applySavedSidebarState();
}

function initColorControls() {
  for (const key of COLOR_KEYS) {
    const input = $(`color-${key}`);
    if (!input) continue;
    input.value = colors[key];
    input.addEventListener('input', () => {
      colors[key] = input.value;
      saveStoredObject('spt-web-radar-colors', colors);
      draw();
    });
  }
  $('resetColors').addEventListener('click', () => {
    Object.assign(colors, DEFAULT_COLORS);
    for (const key of COLOR_KEYS) $(`color-${key}`).value = colors[key];
    saveStoredObject('spt-web-radar-colors', colors);
    draw();
  });
}

function initVisualSettings() {
  const saved = readStoredObject('spt-web-radar-visuals');
  if (Number.isFinite(Number(saved.playerSize))) $('playerSize').value = String(Math.max(6, Math.min(20, Number(saved.playerSize))));
  if (Number.isFinite(Number(saved.entitySize))) $('entitySize').value = String(Math.max(5, Math.min(20, Number(saved.entitySize))));
  if (Number.isFinite(Number(saved.lootSize))) $('lootSize').value = String(Math.max(5, Math.min(20, Number(saved.lootSize))));
  if (Number.isFinite(Number(saved.nameSize))) $('nameSize').value = String(Math.max(8, Math.min(18, Number(saved.nameSize))));
  if (Number.isFinite(Number(saved.lootTextSize))) $('lootTextSize').value = String(Math.max(7, Math.min(20, Number(saved.lootTextSize))));
  if (typeof saved.showNames === 'boolean') $('showNames').checked = saved.showNames;
  const save = () => {
    saveStoredObject('spt-web-radar-visuals', {
      playerSize: Number($('playerSize').value),
      entitySize: Number($('entitySize').value),
      lootSize: Number($('lootSize').value),
      nameSize: Number($('nameSize').value),
      lootTextSize: Number($('lootTextSize').value),
      showNames: $('showNames').checked
    });
    draw();
    renderLists(true);
  };
  $('playerSize').addEventListener('input', save);
  $('entitySize').addEventListener('input', save);
  $('lootSize').addEventListener('input', save);
  $('nameSize').addEventListener('input', save);
  $('lootTextSize').addEventListener('input', save);
  $('showNames').addEventListener('change', save);
}

function drawFavoriteLootIndicator(radius) {
  ctx.save();
  ctx.strokeStyle = '#63d7ff';
  ctx.lineWidth = 1.8;
  ctx.shadowColor = '#42c9ff';
  ctx.shadowBlur = 5;
  ctx.beginPath();
  ctx.arc(0, 0, radius + 3.2, 0, Math.PI * 2);
  ctx.stroke();
  ctx.shadowBlur = 2;
  ctx.beginPath();
  ctx.arc(radius * 0.72, -radius * 0.72, Math.max(2.2, radius * 0.24), 0, Math.PI * 2);
  ctx.fillStyle = '#63d7ff';
  ctx.strokeStyle = '#07131d';
  ctx.lineWidth = 1.2;
  ctx.fill();
  ctx.stroke();
  ctx.restore();
}

function marker(a, v, isLoot = false) {
  const mp = mapPoint(a);
  if (!mp) return;
  const p = v.p(mp[0], mp[1]);
  if (p[0] < -45 || p[0] > width + 45 || p[1] < -45 || p[1] > height + 45) return;
  const lootColor = a.hideoutRequired && $('hideout').checked ? '#58d8e8'
    : a.questRequired && $('quests').checked ? '#c6a9ff' : colors.loot;
  const c = isLoot ? lootColor : actorColor(a);
  ctx.save();
  ctx.translate(p[0], p[1]);

  if (isLoot) {
    const size = Number($('lootSize').value) || 9;
    const dotMode = $('lootDisplayMode').value === 'dots';
    if (dotMode) {
      const hasVertical = $('vertical').checked && Math.abs(verticalDelta(a)) > 1.25;
      const radius = Math.max(hasVertical ? 8 : 2.8, size * 0.34);
      ctx.beginPath();
      ctx.arc(0, 0, radius + 1.2, 0, Math.PI * 2);
      ctx.fillStyle = '#07121b';
      ctx.fill();
      ctx.beginPath();
      ctx.arc(0, 0, radius, 0, Math.PI * 2);
      ctx.fillStyle = c;
      ctx.fill();
      drawVerticalBadge(verticalDelta(a), radius);
      if (isFavorite(a)) drawFavoriteLootIndicator(radius);
    } else {
      const hasVertical = $('vertical').checked && Math.abs(verticalDelta(a)) > 1.25;
      const radius = Math.max(4, size, hasVertical ? 8 : 0);
      ctx.strokeStyle = '#0c1318';
      ctx.lineWidth = Math.max(1.2, size * 0.14);
      const image = itemImageFor(a);
      if (image && image.complete && image.naturalWidth > 0) {
        ctx.fillStyle = '#0c1318';
        ctx.beginPath(); ctx.arc(0, 0, radius + 1.5, 0, Math.PI * 2); ctx.fill();
        ctx.save();
        ctx.beginPath(); ctx.arc(0, 0, radius - 1, 0, Math.PI * 2); ctx.clip();
        ctx.drawImage(image, -radius + 1, -radius + 1, (radius - 1) * 2, (radius - 1) * 2);
        ctx.restore();
        ctx.strokeStyle = c; ctx.lineWidth = Math.max(1.3, size * 0.16);
        ctx.beginPath(); ctx.arc(0, 0, radius + 0.5, 0, Math.PI * 2); ctx.stroke();
      } else {
        ctx.save();
        ctx.rotate(Math.PI / 4);
        ctx.fillStyle = c;
        ctx.fillRect(-radius * 0.55, -radius * 0.55, radius * 1.1, radius * 1.1);
        ctx.strokeRect(-radius * 0.55, -radius * 0.55, radius * 1.1, radius * 1.1);
        ctx.restore();
      }
      drawVerticalBadge(verticalDelta(a), radius);
      if (isFavorite(a)) drawFavoriteLootIndicator(radius);
    }
    // Keep the item name visible in both display modes: icon + name, or dot + name.
    drawLootLabel(a, p[0], p[1]);
    ctx.restore();
    hits.push({ p, a, isLoot });
    return;
  }

  let dir = [0, -1];
  let hasDirection = false;
  if ($('directions').checked && Number.isFinite(Number(a.dx)) && Number.isFinite(Number(a.dz))) {
    const mapped = directionToMap(a.dx, a.dz);
    if (mapped && Math.hypot(mapped[0], mapped[1]) > 0.001) {
      const len = Math.hypot(mapped[0], mapped[1]);
      dir = [mapped[0] / len, mapped[1] / len];
      hasDirection = true;
    }
  }
  const angle = Math.atan2(dir[1], dir[0]) + Math.PI / 2;
  const size = a.kind === 'player'
    ? (Number($('playerSize').value) || 11)
    : (Number($('entitySize').value) || 10);
  const boss = bossDescriptor(a);

  const actorHasVertical = a.kind !== 'player' && state.player && $('vertical').checked && Math.abs(verticalDelta(a)) > 1.25;
  const baseRadius = boss ? size * 1.02 : size * (a.kind === 'player' ? 0.78 : 0.68);
  const radius = actorHasVertical ? Math.max(baseRadius, 8.5) : baseRadius;
  ctx.beginPath();
  ctx.arc(0, 0, radius, 0, Math.PI * 2);
  ctx.fillStyle = boss ? '#111923' : c;
  ctx.strokeStyle = boss ? boss.color : (a.kind === 'player' ? '#e5f4ff' : '#0b141c');
  ctx.lineWidth = boss ? Math.max(1.7, size * 0.2) : Math.max(1.2, size * 0.16);
  if (boss) {
    ctx.shadowColor = boss.color;
    ctx.shadowBlur = 5;
  } else if (a.kind === 'player') {
    ctx.shadowColor = '#78b9ed';
    ctx.shadowBlur = 5;
  }
  ctx.fill();
  ctx.shadowBlur = 0;
  ctx.stroke();

  if (boss) {
    ctx.font = `800 ${Math.max(7, size * (boss.label.length > 1 ? 0.62 : 0.92))}px system-ui`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#f2f6f8';
    ctx.fillText(boss.label, 0, 0.5);
  } else if (a.kind === 'player') {
    ctx.beginPath();
    ctx.arc(0, 0, Math.max(1.5, radius * 0.22), 0, Math.PI * 2);
    ctx.fillStyle = '#f4fbff';
    ctx.fill();
  }

  // A thin heading ray is used consistently for YOU, PMC, bots and bosses.
  if ($('directions').checked && hasDirection) {
    const start = radius * 0.72;
    const length = Math.max(14, size * 1.35);
    ctx.save();
    ctx.rotate(angle);
    ctx.beginPath();
    ctx.moveTo(0, -start);
    ctx.lineTo(0, -(start + length));
    ctx.strokeStyle = boss ? boss.color : (a.kind === 'player' ? '#e1f3ff' : c);
    ctx.lineWidth = Math.max(1.15, Math.min(1.8, size * 0.13));
    ctx.lineCap = 'round';
    ctx.shadowColor = boss ? boss.color : c;
    ctx.shadowBlur = 2.5;
    ctx.stroke();
    ctx.restore();
  }
  // Height relation is compactly embedded inside the circular actor marker.
  if (a.kind !== 'player' && state.player) drawVerticalBadge(verticalDelta(a), radius);

  // Optional name labels; font size is independently adjustable.
  if ($('showNames').checked) {
    const label = a.kind === 'player' ? 'YOU' : String(a.name || a.kind || '').trim();
    if (label) {
      const fontSize = Number($('nameSize').value) || 11;
      ctx.font = `600 ${fontSize}px system-ui`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      const textWidth = ctx.measureText(label).width;
      const labelY = size * 1.1 + 4;
      ctx.fillStyle = 'rgba(10,16,20,.82)';
      ctx.fillRect(-textWidth / 2 - 4, labelY - 1, textWidth + 8, fontSize + 4);
      ctx.fillStyle = boss ? boss.color : '#edf4f8';
      ctx.fillText(label, 0, labelY + 1);
    }
  }

  ctx.restore();
  hits.push({ p, a, isLoot });
}



function corpseOwnerLabel(corpse) {
  const kind = String(corpse?.ownerKind || 'unknown').toLowerCase();
  const ownerType = String(corpse?.ownerType || 'unknown').toLowerCase();
  const typeLabel = ownerType === 'bot' ? ' · БОТ' : ownerType === 'player' ? ' · ИГРОК' : '';
  if (kind === 'pmc') return `PMC${typeLabel}`;
  if (kind === 'scav') return `SCAV${typeLabel}`;
  if (kind === 'boss') return `БОСС${typeLabel}`;
  if (ownerType === 'bot') return 'БОТ';
  if (ownerType === 'player') return 'ИГРОК';
  return 'НЕИЗВЕСТНО';
}

function corpseColor(corpse) {
  const kind = String(corpse?.ownerKind || 'unknown').toLowerCase();
  if (kind === 'pmc') return '#e69aaa';
  if (kind === 'scav') return '#9eb5c5';
  if (kind === 'boss') return '#b9a6e2';
  return '#91a2ae';
}

function drawCorpseSkull(x, y, color) {
  ctx.save();
  // The colored outer ring keeps PMC / Scav / boss corpse types distinguishable.
  ctx.beginPath();
  ctx.arc(x, y, 10.5, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(7,14,22,.97)';
  ctx.fill();
  ctx.strokeStyle = color;
  ctx.lineWidth = 1.6;
  ctx.stroke();

  // Compact skull silhouette, eye sockets, nose and teeth.
  ctx.beginPath();
  ctx.moveTo(x - 5.7, y - 2.2);
  ctx.bezierCurveTo(x - 6.1, y - 6.2, x - 3.2, y - 8.0, x, y - 7.8);
  ctx.bezierCurveTo(x + 3.7, y - 7.8, x + 6.0, y - 5.0, x + 5.6, y - 1.8);
  ctx.lineTo(x + 4.7, y + 3.0);
  ctx.lineTo(x + 2.9, y + 3.0);
  ctx.lineTo(x + 2.9, y + 6.2);
  ctx.lineTo(x + 1.0, y + 6.2);
  ctx.lineTo(x + 1.0, y + 4.3);
  ctx.lineTo(x - 1.0, y + 4.3);
  ctx.lineTo(x - 1.0, y + 6.2);
  ctx.lineTo(x - 2.9, y + 6.2);
  ctx.lineTo(x - 2.9, y + 3.0);
  ctx.lineTo(x - 4.8, y + 3.0);
  ctx.closePath();
  ctx.fillStyle = '#e9e5d9';
  ctx.strokeStyle = '#101a22';
  ctx.lineWidth = 0.8;
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = '#17212a';
  ctx.beginPath();
  ctx.ellipse(x - 2.5, y - 1.8, 1.45, 1.9, -0.15, 0, Math.PI * 2);
  ctx.ellipse(x + 2.5, y - 1.8, 1.45, 1.9, 0.15, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.moveTo(x, y + 0.2);
  ctx.lineTo(x - 1.1, y + 2.1);
  ctx.lineTo(x + 1.1, y + 2.1);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function corpseMarker(corpse, v) {
  const point = mapPoint(corpse);
  if (!point) return;
  const screen = v.p(point[0], point[1]);
  if (screen[0] < -50 || screen[0] > width + 50 || screen[1] < -50 || screen[1] > height + 50) return;
  const [x, y] = screen;
  const color = corpseColor(corpse);
  const label = corpseOwnerLabel(corpse);
  const name = String(corpse.name || 'Неизвестно');
  const shortName = `${label} · ${name}`;

  ctx.save();
  drawCorpseSkull(x, y, color);

  if (zoom >= 0.78) {
    ctx.font = '600 9px system-ui';
    const text = shortName.length > 28 ? shortName.slice(0, 27) + '…' : shortName;
    const labelWidth = Math.min(190, ctx.measureText(text).width + 14);
    const labelX = x + 12;
    const labelY = y - 8;
    ctx.fillStyle = 'rgba(7,14,22,.92)';
    ctx.strokeStyle = color;
    ctx.lineWidth = 0.8;
    ctx.beginPath();
    ctx.roundRect(labelX, labelY, labelWidth, 16, 4);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#e8eff4';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, labelX + 6, labelY + 8);
  }
  ctx.restore();
  hits.push({ p: screen, a: corpse, isCorpse: true });
}

function overlayScreenPoint(position, v) {
  if (!position || !Number.isFinite(Number(position.x)) || !Number.isFinite(Number(position.z))) return null;
  const point = worldToMap(position.x, position.z);
  return point ? v.p(point[0], point[1]) : null;
}

function drawOverlayPolygon(points, v, stroke, fill) {
  if (!Array.isArray(points) || points.length < 3) return null;
  const screen = points.map(point => overlayScreenPoint(point, v)).filter(Boolean);
  if (screen.length < 3) return null;
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(screen[0][0], screen[0][1]);
  for (const point of screen.slice(1)) ctx.lineTo(point[0], point[1]);
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 1.5;
  ctx.setLineDash([5, 3]);
  ctx.fill();
  ctx.stroke();
  ctx.restore();
  return screen;
}

const QUEST_PALETTE = ['#c6a9ff', '#85c9f4', '#e7b66f', '#83d7b6', '#e89db7', '#a8b7ff'];

function questColorFor(taskId) {
  const value = String(taskId || 'quest');
  let hash = 0;
  for (let i = 0; i < value.length; i++) hash = (hash * 31 + value.charCodeAt(i)) | 0;
  return QUEST_PALETTE[Math.abs(hash) % QUEST_PALETTE.length];
}

function colorWithAlpha(hex, alpha) {
  const value = String(hex || '#c6a9ff').replace('#', '');
  const r = parseInt(value.slice(0, 2), 16) || 198;
  const g = parseInt(value.slice(2, 4), 16) || 169;
  const b = parseInt(value.slice(4, 6), 16) || 255;
  return `rgba(${r},${g},${b},${alpha})`;
}

function drawQuestMagnifier(x, y, color, size = 8) {
  ctx.save();
  ctx.fillStyle = '#171d2a';
  ctx.strokeStyle = color;
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.arc(x, y, size, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  const glassRadius = size * 0.34;
  ctx.beginPath();
  ctx.arc(x - size * 0.10, y - size * 0.10, glassRadius, 0, Math.PI * 2);
  ctx.moveTo(x + size * 0.12, y + size * 0.12);
  ctx.lineTo(x + size * 0.48, y + size * 0.48);
  ctx.strokeStyle = '#f1eaff';
  ctx.lineWidth = Math.max(1.2, size * 0.19);
  ctx.lineCap = 'round';
  ctx.stroke();
  ctx.restore();
}

function drawMapOverlays(v) {
  if ($('exits').checked) {
    for (const exit of (state.extracts || [])) {
      const position = exit.position || (exit.outline?.length ? {
        x: exit.outline.reduce((sum, p) => sum + p.x, 0) / exit.outline.length,
        y: exit.outline.reduce((sum, p) => sum + p.y, 0) / exit.outline.length,
        z: exit.outline.reduce((sum, p) => sum + p.z, 0) / exit.outline.length,
      } : null);
      const screen = overlayScreenPoint(position, v);
      if (!screen) continue;
      if (exit.outline?.length > 2) {
        drawOverlayPolygon(exit.outline, v, 'rgba(116,224,174,.85)', 'rgba(67,181,125,.13)');
      }
      const [x, y] = screen;
      ctx.save();
      ctx.fillStyle = '#10251f';
      ctx.strokeStyle = '#71e0aa';
      ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.arc(x, y, 7, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#baf7d7';
      ctx.font = '800 8px system-ui';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('E', x, y + 0.5);
      if (zoom > 0.8) {
        const label = String(exit.name || 'Выход').slice(0, 25);
        ctx.font = '600 9px system-ui';
        const w = ctx.measureText(label).width;
        ctx.fillStyle = 'rgba(8,16,14,.88)';
        ctx.fillRect(x + 10, y - 7, w + 8, 14);
        ctx.fillStyle = '#c9f3dc';
        ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
        ctx.fillText(label, x + 14, y);
      }
      ctx.restore();
      hits.push({ p: screen, a: exit, isExit: true });
    }

    for (const transit of (state.transits || [])) {
      const transitPosition = transit.position || (transit.outline?.length ? {
        x: transit.outline.reduce((sum, point) => sum + point.x, 0) / transit.outline.length,
        y: transit.outline.reduce((sum, point) => sum + point.y, 0) / transit.outline.length,
        z: transit.outline.reduce((sum, point) => sum + point.z, 0) / transit.outline.length,
      } : null);
      const screen = overlayScreenPoint(transitPosition, v);
      if (!screen) continue;
      if (transit.outline?.length > 2) {
        drawOverlayPolygon(transit.outline, v, 'rgba(121,216,240,.85)', 'rgba(75,166,200,.12)');
      }
      const [x, y] = screen;
      ctx.save();
      ctx.fillStyle = '#10212b';
      ctx.strokeStyle = '#79d8f0';
      ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.rect(x - 6, y - 6, 12, 12); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#c9f4ff';
      ctx.font = '800 8px system-ui';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('T', x, y + 0.5);
      if (zoom > 1) {
        ctx.font = '600 9px system-ui';
        ctx.fillStyle = '#c9f4ff';
        ctx.textAlign = 'left';
        ctx.fillText(String(transit.name || 'Переход').slice(0, 24), x + 9, y);
      }
      ctx.restore();
      hits.push({ p: screen, a: transit, isExit: true });
    }
  }

  if (!$('quests').checked) return;
  for (const objective of (state.questObjectives || [])) {
    const objectiveMaps = objective.maps || [];
    const questColor = questColorFor(objective.taskId);
    for (const zone of (objective.zones || [])) {
      if (zone.mapKey && zone.mapKey !== currentMapKey) continue;
      if (!zone.mapKey && objectiveMaps.length && !objectiveMaps.includes(currentMapKey)) continue;
      let screen = null;
      if (zone.outline?.length > 2) {
        const polygon = drawOverlayPolygon(
          zone.outline,
          v,
          questColor,
          colorWithAlpha(questColor, 0.16)
        );
        if (polygon?.length) {
          screen = [
            polygon.reduce((sum, point) => sum + point[0], 0) / polygon.length,
            polygon.reduce((sum, point) => sum + point[1], 0) / polygon.length,
          ];
        }
      }
      if (!screen && zone.position) screen = overlayScreenPoint(zone.position, v);
      if (!screen) continue;
      const [x, y] = screen;
      const zoneY = Number(zone.position?.y ?? (
        zone.outline?.length
          ? zone.outline.reduce((sum, point) => sum + Number(point.y || 0), 0) / zone.outline.length
          : NaN
      ));
      const floorDelta = Number.isFinite(zoneY) && Number.isFinite(Number(state.player?.y))
        ? zoneY - Number(state.player.y) : 0;
      const floorGlyph = $('vertical').checked ? verticalArrow(floorDelta) : '';
      drawQuestMagnifier(x, y, questColor, 8);
      if (floorGlyph) {
        ctx.save();
        ctx.font = '800 12px system-ui';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillStyle = floorDelta > 0 ? '#8bd2ff' : '#ffd27a';
        ctx.strokeStyle = '#101519';
        ctx.lineWidth = 2.5;
        ctx.strokeText(floorGlyph, x - 12, y - 2);
        ctx.fillText(floorGlyph, x - 12, y - 2);
        ctx.restore();
      }
      hits.push({ p: screen, a: objective, isQuest: true });
    }

    for (const location of (objective.possibleLocations || [])) {
      if (location.mapKey && location.mapKey !== currentMapKey) continue;
      for (const position of (location.positions || [])) {
        const screen = overlayScreenPoint(position, v);
        if (!screen) continue;
        const [x, y] = screen;
        drawQuestMagnifier(x, y, questColor, 6);
        hits.push({ p: screen, a: objective, isQuest: true });
      }
    }
  }
}

function renderQuestList() {
  const list = $('questList');
  if (!list) return;
  list.replaceChildren();
  if (!$('quests').checked) {
    const empty = document.createElement('div'); empty.className = 'empty';
    empty.textContent = 'Квестовая система отключена.';
    list.append(empty);
    $('questCount').textContent = 'выкл.';
    return;
  }
  const objectives = state.questObjectives || [];
  $('questCount').textContent = String(new Set(objectives.map(x => x.taskId)).size || state.activeQuestCount || 0);
  if (!state.questDataReady) {
    const empty = document.createElement('div'); empty.className = 'empty';
    empty.textContent = 'Каталог заданий не загружен. Запусти SYNC.cmd.';
    list.append(empty);
    return;
  }
  if (state.activeQuestCount && !state.matchedQuestCount) {
    const empty = document.createElement('div'); empty.className = 'empty';
    empty.textContent = 'SPT передал активные задания, но их ID не совпали с каталогом. Обнови SYNC.cmd; если не поможет — пришли диагностику квестов.';
    list.append(empty);
    return;
  }
  if (!objectives.length) {
    const empty = document.createElement('div'); empty.className = 'empty';
    if (!state.activeQuestCount) {
      empty.textContent = 'SPT не передал активных заданий. Проверь, что квест принят, и смотри диагностику источника ниже.';
    } else {
      empty.textContent = 'Активные задания найдены, но для этой карты каталог не содержит координатных зон или точек. Список условий доступен в диагностике.';
    }
    list.append(empty);
    return;
  }
  for (const objective of objectives) {
    const row = document.createElement('div');
    row.className = 'quest-row';
    const title = document.createElement('b');
    title.textContent = objective.taskName || 'Квест';
    title.style.color = questColorFor(objective.taskId);
    const description = document.createElement('span');
    description.textContent = objective.description || objective.type || 'Задание';
    const meta = document.createElement('small');
    const zones = (objective.zones || []).length;
    const locations = (objective.possibleLocations || []).reduce((sum, item) => sum + (item.positions || []).length, 0);
    const compareLabels = {
      greaterThan: '>', greaterThanOrEqual: '≥',
      lessThan: '<', lessThanOrEqual: '≤', equal: '='
    };
    const distanceRule = objective.distance && typeof objective.distance === 'object'
      ? `дистанция ${compareLabels[objective.distance.compareMethod] || objective.distance.compareMethod || ''} ${objective.distance.value ?? ''} м`.trim()
      : '';
    const targets = (objective.targetNames || []).join(', ');
    const zoneNames = (objective.zoneNames || []).join(', ');
    const extra = [distanceRule, targets, zoneNames, objective.exitName].filter(Boolean).join(' · ');
    meta.textContent = [
      zones ? `зон: ${zones}` : '',
      locations ? `точек: ${locations}` : '',
      extra,
      objective.optional ? 'опционально' : ''
    ].filter(Boolean).join(' · ');
    row.append(title, description);
    if (meta.textContent) row.append(meta);
    list.append(row);
  }
}

function draw() {
  if (!ctx) return;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  hits = [];
  const v = view();
  drawBackground(v);
  const canPlace = currentMapKey === 'demo' || (!!currentMap && mapImageReady);
  if (state.active && canPlace) {
    drawMapOverlays(v);
    if ($('corpses').checked) (state.corpses || []).forEach(corpse => corpseMarker(corpse, v));
    const actors = visibleActors();
    const loot = filteredLoot();
    if ($('loot').checked) loot.forEach(item => marker(item, v, true));
    actors.forEach(actor => marker(actor, v));
    // Keep the local position visible even when the remote-player layer is disabled.
    if (state.player) marker(state.player, v);
  }

  const notes = [];
  if (!state.active) notes.push(state.error || 'Ожидание рейда SPT');
  if (state.active && currentMapKey !== 'demo' && !currentMap) notes.push('Для этой локации пока нет локальной SVG-карты.');
  if (state.active && currentMap && !mapImageReady && !mapImageError) notes.push('Загружаю локальную SVG-карту…');
  if (mapImageError) notes.push(mapImageError);
  $('notice').textContent = notes.join('\n');
  if (state.active) {
    const visibleBots = visibleActors().length;
    const corpseTotal = $('corpses').checked ? (state.corpses || []).length : 'выкл.';
    const lootCount = $('loot').checked ? filteredLoot().length : 'выкл.';
    $('counts').textContent = document.body.classList.contains('layout-mobile')
      ? `Сущ. ${visibleBots} · Труп. ${corpseTotal} · Лут ${lootCount}`
      : `Сущности ${visibleBots} · Трупы ${corpseTotal} · Лут ${lootCount}/${(state.loot || []).length}`;
  }
}

function resize() {
  const rect = canvas.getBoundingClientRect();
  width = Math.max(1, rect.width); height = Math.max(1, rect.height);
  dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
  draw();
}

function recenter() {
  if (!state.player) return;
  const point = worldToMap(state.player.x, state.player.z);
  if (point) { center = point; $('follow').checked = true; draw(); }
}

function setZoom(next, x = width / 2, y = height / 2) {
  const anchor = view().un(x, y);
  zoom = Math.max(0.35, Math.min(20, next));
  const after = view().un(x, y);
  center = [center[0] + anchor[0] - after[0], center[1] + anchor[1] - after[1]];
  draw();
}

function setDetail(text) { $('detail').textContent = text; }

function handleMapClick(x, y) {
  const nearest = hits.map(hit => ({ ...hit, d: Math.hypot(hit.p[0] - x, hit.p[1] - y) })).sort((a, b) => a.d - b.d)[0];
  if (!nearest || nearest.d >= 20) return;
  const item = nearest.a;
  if (nearest.isLoot) {
    setItemDetail(item);
  } else if (nearest.isCorpse) {
    setDetail(`Труп · ${corpseOwnerLabel(item)} · ${item.name || 'Имя неизвестно'} · ${item.side || 'сторона неизвестна'} · ${Math.round(distance(item))} м · ${verticalLevelText(verticalDelta(item))}`);
  } else if (nearest.isExit) {
    setDetail(`${item.kind === 'transit' ? 'Переход' : 'Выход'} · ${item.name || 'без названия'}${item.faction ? ` · ${item.faction}` : ''}${item.conditions ? ` · ${item.conditions}` : ''}`);
  } else if (nearest.isQuest) {
    setDetail(`Квест · ${item.taskName || ''} · ${item.description || ''}`);
  } else {
    const dy = Number(item.y) - Number(state.player?.y || 0);
    const level = dy > 1.25 ? `выше на ${dy.toFixed(1)} м` : dy < -1.25 ? `ниже на ${Math.abs(dy).toFixed(1)} м` : 'на одном уровне';
    setDetail(`${item.kind || 'bot'} · ${item.name || ''} · ${Math.round(distance(item))} м · ${level} · направление: ${item.directionSource || 'нет данных'}`);
  }
}


canvas.addEventListener('pointerdown', e => {
  canvas.setPointerCapture(e.pointerId);
  if (!fingers.size) moved = false;
  fingers.set(e.pointerId, [e.offsetX, e.offsetY]);
});
canvas.addEventListener('pointermove', e => {
  if (!fingers.has(e.pointerId)) return;
  const old = fingers.get(e.pointerId);
  const now = [e.offsetX, e.offsetY];
  const other = [...fingers.entries()].find(([id]) => id !== e.pointerId)?.[1];
  if (Math.hypot(now[0] - old[0], now[1] - old[1]) > 1.5) moved = true;
  if (other) {
    const a = Math.hypot(old[0] - other[0], old[1] - other[1]);
    const b = Math.hypot(now[0] - other[0], now[1] - other[1]);
    if (a > 5 && b > 5) setZoom(zoom * b / a, (now[0] + other[0]) / 2, (now[1] + other[1]) / 2);
  } else if (moved) {
    $('follow').checked = false;
    const scale = view().scale;
    center = [center[0] - (now[0] - old[0]) / scale, center[1] - (now[1] - old[1]) / scale];
    draw();
  }
  fingers.set(e.pointerId, now);
});
canvas.addEventListener('pointerup', e => {
  fingers.delete(e.pointerId);
  if (moved || fingers.size) return;
  handleMapClick(e.offsetX, e.offsetY);
});
canvas.addEventListener('pointercancel', e => fingers.delete(e.pointerId));
canvas.addEventListener('wheel', e => { e.preventDefault(); setZoom(zoom * Math.exp(-e.deltaY * 0.001), e.offsetX, e.offsetY); }, { passive: false });

$('plus').onclick = () => setZoom(zoom * 1.35);
$('minus').onclick = () => setZoom(zoom / 1.35);
$('center').onclick = recenter;
$('floorSelect').addEventListener('change', () => {
  floorMode = $('floorSelect').value;
  const desired = resolveFloorId();
  updateFloorMergeControl(desired);
  if (currentMapKey && currentMap && desired) loadMapImage(currentMapKey, desired);
});
$('floorMerge').checked = floorMergeEnabled;
$('floorMerge').addEventListener('change', () => {
  floorMergeEnabled = $('floorMerge').checked;
  try { localStorage.setItem('spt-web-radar-floor-merge', String(floorMergeEnabled)); } catch {}
  const desired = resolveFloorId();
  if (currentMapKey && currentMap && desired) loadMapImage(currentMapKey, desired);
});
for (const id of ['category', 'search', 'sort']) {
  $(id).addEventListener('input', () => { draw(); renderLists(true); });
  $(id).addEventListener('change', () => { draw(); renderLists(true); });
}
$('price').addEventListener('input', () => {
  $('priceInput').value = String(Number($('price').value) || 0);
  $('priceValue').textContent = `${Math.round(Number($('price').value) || 0).toLocaleString('ru-RU')} ₽`;
  draw();
  renderLists(true);
});
const syncManualPrice = commit => {
  const field = $('priceInput');
  if (!field.value.trim() && !commit) return;
  const max = Number($('price').max) || 5000000;
  const value = Math.max(0, Math.min(max, Number(field.value) || 0));
  $('price').value = String(value);
  if (commit) field.value = String(value);
  $('priceValue').textContent = `${Math.round(value).toLocaleString('ru-RU')} ₽`;
  draw();
  renderLists(true);
};
$('priceInput').addEventListener('input', () => syncManualPrice(false));
$('priceInput').addEventListener('change', () => syncManualPrice(true));
new ResizeObserver(resize).observe(canvas);
$('desktopMode').addEventListener('click', () => applyLayout('desktop'));
$('mobileMode').addEventListener('click', () => applyLayout('mobile'));
initLayout();
initColorControls();
initLayerControls();
initVisualSettings();
initLootDisplayMode();
initSidebarControls();
initCollapsiblePanels();
initItemCatalog();
updatePriceSliderBounds();

async function tick() {
  if (fetching) return;
  fetching = true;
  try {
    state = await api('/api/state');
    lastOk = Date.now();
    if (state.active) {
      const key = state.map || 'unknown';
      if (key !== currentMapKey) setMap(key);
      else updateAutoFloor();
      $('status').textContent = state.demo ? 'DEMO · искусственные данные' : 'LIVE · SPT solo';
      if ($('follow').checked) {
        const point = worldToMap(state.player?.x, state.player?.z);
        if (point) center = point;
      }
      $('coords').textContent = state.player ? `Координаты игрока: X ${Number(state.player.x).toFixed(1)} · Y ${Number(state.player.y).toFixed(1)} · Z ${Number(state.player.z).toFixed(1)}` : 'Координаты игрока: —';
      $('actorStatus').textContent = state.botStatus || 'Сущности: нет дополнительной диагностики';
      $('lootStatus').textContent = state.lootStatus || 'Лут: нет дополнительной диагностики';
      const qd = state.questDiagnostics || {};
      const pluginDiag = String(qd.plugin || '');
      $('questDebug').textContent = pluginDiag ? `Диагностика: ${pluginDiag}` : '';
      if (!state.questDataReady) {
        $('questStatus').textContent = 'Квесты: каталог не загружен — запусти SYNC.cmd';
        $('questStatus').title = pluginDiag;
      } else {
        const zones = Number(qd.zonesOnMap || 0) + Number(qd.possibleLocationsOnMap || 0);
        let questLine = `Квесты: ${state.activeQuestCount || 0} активных · ${state.matchedQuestCount || 0} распознано · ${zones} координат`;
        if (state.activeQuestCount && !state.matchedQuestCount) questLine += ' · ID не совпали с каталогом';
        else if (!state.activeQuestCount) questLine += ' · SPT не передал активные задания';
        else if (!zones) questLine += ' · для этой карты координат нет';
        $('questStatus').textContent = questLine;
        $('questStatus').title = [qd.map ? `Карта: ${qd.map}` : '', pluginDiag, qd.unmatchedIds?.length ? `Не найдены ID: ${qd.unmatchedIds.join(', ')}` : ''].filter(Boolean).join('\n');
      }
      $('hideoutStatus').textContent = state.hideoutStatus || 'Hideout: нет данных';
      updatePriceSliderBounds();
      draw();
      if (Date.now() - lastListRender > 500) { renderLists(); lastListRender = Date.now(); }
    } else {
      $('status').textContent = 'Нет рейда';
      $('counts').textContent = '—';
      $('coords').textContent = 'Координаты игрока: —';
      $('actorStatus').textContent = 'Сущности: нет активного рейда';
      $('lootStatus').textContent = 'Лут: нет активного рейда';
      if ($('lootCount').textContent !== '0' || listSignature) {
        $('lootCount').textContent = '0';
        $('lootList').innerHTML = '<div class="empty">Нет активного рейда. Выбирай предметы в каталоге выше.</div>';
        listSignature = '';
      }
      $('questStatus').textContent = 'Квесты: нет активного рейда';
      $('questDebug').textContent = '';
      $('hideoutStatus').textContent = 'Hideout: нет активного рейда';
      $('corpseCount').textContent = '0';
      $('corpseList').innerHTML = '<div class="empty">Нет активного рейда.</div>';
      renderQuestList();
      draw();
    }
  } catch (error) {
    if (Date.now() - lastOk > 1500) {
      state = { active: false, error: 'Связь потеряна: ' + error.message };
      $('status').textContent = 'OFFLINE'; $('counts').textContent = '—'; draw();
    }
  } finally { fetching = false; }
}

async function init() {
  try {
    mapCatalog = await api('/api/maps');
    await tick();
    setInterval(tick, 250);
  } catch (error) {
    $('status').textContent = 'Ошибка подключения';
    $('notice').textContent = error.message + ' — открой полную ссылку из консоли.';
  }
}
init();
