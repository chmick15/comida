const app = document.getElementById('app');
const toast = document.getElementById('toast');
const state = { csrf: sessionStorage.getItem('comida_csrf') || '' };
const statusLabels = { verified: 'Vérifié', partial: 'Partiellement vérifié', estimated: 'Estimé', unverified: 'Non vérifié', obsolete: 'Obsolète', unavailable: 'Indisponible' };
const dayNames = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche'];
const locationLabels = { fridge: 'Réfrigérateur', cupboard: 'Placards', freezer: 'Congélateur' };

function esc(value) {
  return String(value ?? '').replace(/[&<>'"]/g, character => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' })[character]);
}

function num(value) {
  return value === '' || value === null || value === undefined ? null : Number(value);
}

function bool(form, name) {
  return Boolean(form.elements[name] && form.elements[name].checked);
}

function lines(value) {
  return String(value || '').split('\n').map(item => item.trim()).filter(Boolean);
}

function localISO(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function isoToday() {
  return localISO(new Date());
}

function currentWeek() {
  const date = new Date();
  const day = (date.getDay() + 6) % 7;
  date.setDate(date.getDate() - day);
  return localISO(date);
}

function formatDate(value) {
  if (!value) return '—';
  const date = new Date(String(value).length === 10 ? `${value}T12:00:00` : String(value).replace(' ', 'T'));
  return Number.isNaN(date.getTime()) ? esc(value) : date.toLocaleDateString('fr-FR');
}

function formatNumber(value, digits = 1) {
  return value === null || value === undefined ? '—' : Number(value).toLocaleString('fr-FR', { maximumFractionDigits: digits });
}

function badge(status) {
  return `<span class="badge ${esc(status)}">${esc(statusLabels[status] || status || 'Inconnu')}</span>`;
}

function notify(message, error = false) {
  toast.textContent = message;
  toast.className = `toast show${error ? ' error' : ''}`;
  clearTimeout(notify.timer);
  notify.timer = setTimeout(() => { toast.className = 'toast'; }, 4200);
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.csrf) headers['X-CSRF-Token'] = state.csrf;
  if (options.json !== undefined) {
    headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(options.json);
  }
  const response = await fetch(`/api${path}`, { ...options, headers });
  if (response.status === 401 && !path.startsWith('/auth')) {
    renderLogin();
    const error = new Error('Authentification requise');
    error.auth = true;
    throw error;
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data);
    throw new Error(detail);
  }
  return data;
}

function pageHead(eyebrow, title, description = '', actions = '') {
  return `<div class="page-head"><div><div class="eyebrow">${esc(eyebrow)}</div><h1>${esc(title)}</h1>${description ? `<p>${esc(description)}</p>` : ''}</div><div class="actions">${actions}</div></div>`;
}

function empty(message) {
  return `<div class="empty">${esc(message)}</div>`;
}

function field(label, name, value = '', options = {}) {
  const { type = 'text', full = false, placeholder = '', min = '', max = '', step = '', required = false } = options;
  return `<div class="field${full ? ' full' : ''}"><label for="f-${esc(name)}">${esc(label)}</label><input id="f-${esc(name)}" name="${esc(name)}" type="${esc(type)}" value="${esc(value ?? '')}" placeholder="${esc(placeholder)}" ${min !== '' ? `min="${esc(min)}"` : ''} ${max !== '' ? `max="${esc(max)}"` : ''} ${step !== '' ? `step="${esc(step)}"` : ''} ${required ? 'required' : ''}></div>`;
}

function selectField(label, name, value, choices, full = false) {
  return `<div class="field${full ? ' full' : ''}"><label for="f-${esc(name)}">${esc(label)}</label><select id="f-${esc(name)}" name="${esc(name)}">${choices.map(choice => {
    const [key, labelText] = Array.isArray(choice) ? choice : [choice, choice];
    return `<option value="${esc(key)}" ${String(value) === String(key) ? 'selected' : ''}>${esc(labelText)}</option>`;
  }).join('')}</select></div>`;
}

function textArea(label, name, value = '', full = true) {
  return `<div class="field${full ? ' full' : ''}"><label for="f-${esc(name)}">${esc(label)}</label><textarea id="f-${esc(name)}" name="${esc(name)}">${esc(value ?? '')}</textarea></div>`;
}

function parseHash() {
  const raw = location.hash.replace(/^#\/?/, '') || 'dashboard';
  const [path, query = ''] = raw.split('?');
  return { parts: path.split('/').filter(Boolean), params: new URLSearchParams(query) };
}

function setActive(section) {
  const parentSections = { batch: 'nutrition', metrics: 'sport', equipment: 'sport' };
  document.querySelectorAll('[data-nav]').forEach(link => {
    const isParent = link.closest('.bottom-nav') && link.dataset.nav === parentSections[section];
    link.classList.toggle('active', link.dataset.nav === section || isParent);
  });
}

function chart(points, label) {
  if (!points.length) return empty('Aucune donnée pour le graphique');
  const values = points.map(point => Number(point.value) || 0);
  const max = Math.max(...values, 1);
  const coordinates = values.map((value, index) => {
    const x = values.length === 1 ? 300 : 20 + index * (560 / (values.length - 1));
    const y = 190 - (value / max) * 160;
    return `${x},${y}`;
  }).join(' ');
  const circles = values.map((value, index) => {
    const x = values.length === 1 ? 300 : 20 + index * (560 / (values.length - 1));
    const y = 190 - (value / max) * 160;
    return `<circle cx="${x}" cy="${y}" r="5"><title>${esc(points[index].label)} : ${esc(value)}</title></circle>`;
  }).join('');
  return `<svg class="chart" viewBox="0 0 600 220" role="img" aria-label="${esc(label)}"><polyline points="${coordinates}"></polyline>${circles}</svg>`;
}

function mediaFigure(media, name) {
  const source = media.url || (media.path ? `/static/${media.path}` : '');
  if (!source) return '';
  const caption = media.kind === 'gif'
    ? `Animation · ${media.license || 'Licence non renseignée'}`
    : `${media.frame_order === 0 ? 'Position de départ' : 'Position d’arrivée'} · ${media.license || 'Licence non renseignée'}`;
  if (media.kind === 'video') {
    return `<figure><video controls src="${esc(source)}"></video><figcaption>${esc(caption)}</figcaption></figure>`;
  }
  return `<figure><img src="${esc(source)}" alt="${esc(name)}" loading="lazy"><figcaption>${esc(caption)}</figcaption></figure>`;
}

async function renderDashboard() {
  setActive('dashboard');
  const [bootstrap, menu, workouts] = await Promise.all([
    api('/bootstrap'),
    api(`/menu?week_start=${currentWeek()}`),
    api('/workouts'),
  ]);
  const needs = bootstrap.needs;
  const todaySlots = menu.slots.filter(slot => slot.day_of_week === (new Date().getDay() + 6) % 7);
  app.innerHTML = `${pageHead('Vue d’ensemble', 'Bonjour', 'Votre espace local, privé et hors ligne.', '<a class="button" href="#/sport/session">Commencer une séance</a>')}
    <div class="grid four">
      <a class="card" href="#/settings"><div class="metric">${needs.calories ? formatNumber(needs.calories, 0) : '—'}<small>Calories estimées / jour</small></div>${needs.missing.length ? `<p class="small muted">${esc(needs.missing[0])}</p>` : '<p class="small accent">Mifflin-St Jeor</p>'}</a>
      <a class="card" href="#/nutrition/recipes"><div class="metric">${bootstrap.counts.recipes}<small>Recettes sourcées</small></div></a>
      <a class="card" href="#/sport/programs"><div class="metric">${bootstrap.counts.programs}<small>Programmes</small></div></a>
      <a class="card" href="#/sport/history"><div class="metric">${bootstrap.counts.workouts}<small>Séances enregistrées</small></div></a>
    </div>
    <div class="grid two" style="margin-top:18px">
      <section class="card"><h2>Repas d’aujourd’hui</h2>${todaySlots.length ? `<div class="list">${todaySlots.map(slot => `<div class="row"><div class="row-main"><div class="row-title">${esc(slot.recipe?.name || slot.label)}</div><div class="row-sub">${esc(slot.time || '')} · ${slot.item?.validated ? 'Validé' : 'À valider'}</div></div><a class="button ghost small" href="#/nutrition/menu">Ouvrir</a></div>`).join('')}</div>` : empty('Aucun créneau configuré pour aujourd’hui')}</section>
      <section class="card"><h2>Dernière séance</h2>${workouts.length ? `<div class="metric">${formatNumber(workouts[0].stats.volume_kg, 0)} kg<small>Volume · ${formatDate(workouts[0].started_at)}</small></div><p class="muted">${workouts[0].stats.sets} séries · ${workouts[0].stats.repetitions} répétitions</p><a class="button ghost small" href="#/sport/history">Voir l’historique</a>` : empty('Aucune séance enregistrée')}</section>
    </div>`;
}

async function renderNutrition() {
  setActive('nutrition');
  const [bootstrap, stocks, menu] = await Promise.all([api('/bootstrap'), api('/stocks'), api(`/menu?week_start=${currentWeek()}`)]);
  const expiring = stocks.filter(lot => lot.expiry_date && lot.expiry_date <= isoToday()).length;
  app.innerHTML = `${pageHead('Nutrition', 'Alimentation', 'Recettes, stocks, menus et budget restent indépendants du sport.')}
    <div class="grid three">
      <a class="card" href="#/nutrition/recipes"><h2>Recettes</h2><div class="metric">${bootstrap.counts.recipes}<small>Bibliothèque locale</small></div><p class="muted">Sources, portions et nutriments</p></a>
      <a class="card" href="#/nutrition/stocks"><h2>Stocks</h2><div class="metric">${stocks.length}<small>Lots suivis</small></div><p class="${expiring ? 'danger' : 'muted'}">${expiring} lot(s) à péremption dépassée</p></a>
      <a class="card" href="#/nutrition/menu"><h2>Menu de la semaine</h2><div class="metric">${menu.slots.filter(slot => slot.item).length}<small>Repas planifiés</small></div><p class="muted">${esc(menu.mode)}</p></a>
      <a class="card" href="#/nutrition/batch"><h2>Batch cooking</h2><div class="metric">Préparer</div><p class="muted">Temps disponible et ingrédients communs</p></a>
      <a class="card" href="#/nutrition/shopping"><h2>Courses</h2><div class="metric">Optimiser</div><p class="muted">Stocks déduits, prix jamais inventés</p></a>
    </div>
    <div class="grid two" style="margin-top:18px">
      <section class="card"><h2>Besoins estimés</h2><div class="metric">${bootstrap.needs.calories ? formatNumber(bootstrap.needs.calories, 0) : '—'}<small>kcal / jour</small></div><p class="muted">Protéines ${formatNumber(bootstrap.needs.protein_g)} g · Glucides ${formatNumber(bootstrap.needs.carbs_g)} g · Lipides ${formatNumber(bootstrap.needs.fat_g)} g</p><a class="button ghost small" href="#/settings">Configurer le profil</a></section>
      <section class="card"><h2>Budget hebdomadaire</h2><div class="metric">${formatNumber(bootstrap.nutrition_settings.weekly_budget_min, 0)}–${formatNumber(bootstrap.nutrition_settings.weekly_budget_max, 0)} €<small>Objectif indicatif</small></div><a class="button ghost small" href="#/nutrition/shopping">Voir les courses</a></section>
    </div>`;
}

async function renderRecipes(editId = null) {
  setActive('recipes');
  if (editId) return renderRecipeForm(editId);
  const [recipes, foods] = await Promise.all([api('/recipes'), api('/foods')]);
  const { params } = parseHash();
  const query = params.get('q') || '';
  const favoritesOnly = params.get('favorite') === '1';
  const visibleRecipes = recipes.filter(recipe => (!query || `${recipe.name} ${recipe.category || ''}`.toLowerCase().includes(query.toLowerCase())) && (!favoritesOnly || recipe.favorite));
  app.innerHTML = `${pageHead('Nutrition', 'Recettes', 'Chaque recette conserve sa source, ses adaptations et son statut de vérification.', '<a class="button" href="#/nutrition/recipes/new">Nouvelle recette</a>')}
    <form data-form="recipe-search" class="card"><div class="actions"><input name="q" value="${esc(query)}" placeholder="Rechercher une recette" style="max-width:420px"><label class="checkbox"><input type="checkbox" name="favorite" ${favoritesOnly ? 'checked' : ''}> Favoris</label><button class="button ghost" type="submit">Filtrer</button></div></form>
    ${visibleRecipes.length ? `<div class="grid three">${visibleRecipes.map(recipe => `<article class="card"><div class="actions" style="justify-content:space-between"><h2>${esc(recipe.name)}</h2>${badge(recipe.status)}</div><p class="muted">${esc(recipe.category || 'Sans catégorie')} · ${recipe.prep_minutes ?? '—'} min · ${recipe.portions} portion(s)</p><p class="small">${recipe.nutrition_complete ? `${formatNumber(recipe.nutrition.calories_kcal, 0)} kcal · ${formatNumber(recipe.nutrition.protein_g)} g protéines` : 'Nutriments incomplets'}</p><p class="small ${recipe.excluded ? 'danger' : 'muted'}">${recipe.excluded ? esc(recipe.exclusion_reasons.join(', ')) : recipe.cost_complete ? `${formatNumber(recipe.estimated_cost, 2)} € estimés` : 'Coût incomplet'}</p><div class="actions"><a class="button ghost small" href="#/nutrition/recipes/${recipe.id}/view">Ouvrir les détails</a></div></article>`).join('')}</div>` : empty('Aucune recette ne correspond. Ajoutez une recette avec sa source réelle.')}
    <details class="card details"><summary>Ajouter un aliment nutritionnel</summary><form data-form="food" class="form-grid" style="margin-top:18px">
      ${field('Nom', 'name', '', { required: true })}${field('Catégorie', 'category')}
      ${selectField('Unité', 'unit', 'g', [['g', 'g'], ['kg', 'kg'], ['ml', 'ml'], ['l', 'l'], ['unit', 'unité']])}
      ${selectField('Statut', 'status', 'unverified', Object.entries(statusLabels))}
      ${field('Calories / base', 'calories_kcal', '', { type: 'number', step: '0.1' })}${field('Protéines / base', 'protein_g', '', { type: 'number', step: '0.1' })}
      ${field('Glucides / base', 'carbs_g', '', { type: 'number', step: '0.1' })}${field('Lipides / base', 'fat_g', '', { type: 'number', step: '0.1' })}
      ${field('Quantité de base', 'nutrient_basis_qty', '100', { type: 'number', step: '0.1' })}${selectField('Unité de base', 'nutrient_basis_unit', 'g', [['g', 'g'], ['kg', 'kg'], ['ml', 'ml'], ['l', 'l'], ['unit', 'unité']])}
      <label class="checkbox full"><input type="checkbox" name="excluded"> Exclure cet aliment</label>${field('Raison de l’exclusion', 'exclusion_reason', '', { full: true })}
      <div class="full"><button class="button" type="submit">Enregistrer l’aliment</button></div>
    </form></details>`;
}

function ingredientRow(ingredient = {}, foods = []) {
  const options = [`<option value="">Aliment non lié</option>`, ...foods.map(food => `<option value="${food.id}" ${ingredient.food_id === food.id ? 'selected' : ''}>${esc(food.name)}</option>`)].join('');
  return `<div class="ingredient-row"><select class="ing-food" aria-label="Aliment">${options}</select><input class="ing-name" aria-label="Nom de l’ingrédient" placeholder="Nom" value="${esc(ingredient.name || '')}" required><input class="ing-qty" aria-label="Quantité" type="number" min="0" step="0.001" value="${esc(ingredient.quantity ?? '')}" required><select class="ing-unit" aria-label="Unité">${['g', 'kg', 'ml', 'l', 'unit'].map(unit => `<option ${ingredient.unit === unit ? 'selected' : ''}>${unit}</option>`).join('')}</select><label class="checkbox"><input class="ing-optional" type="checkbox" ${ingredient.optional ? 'checked' : ''}> Facultatif</label><button class="button danger small" type="button" data-action="remove-ingredient">Retirer</button></div>`;
}

async function renderRecipeDetail(id) {
  setActive('recipes');
  const [initial, history, cost] = await Promise.all([api(`/recipes/${id}`), api(`/recipes/${id}/history`), api(`/recipes/${id}/cost`)]);
  const recipe = initial.requested_portions === initial.portions ? initial : await api(`/recipes/${id}?portions=${initial.portions}`);
  const nutrition = recipe.nutrition || {};
  const source = recipe.source_url ? `<a href="${esc(recipe.source_url)}" target="_blank" rel="noopener noreferrer">Consulter la source</a>` : 'Source non renseignée';
  app.innerHTML = `${pageHead('Nutrition', recipe.name, `${recipe.category || 'Recette'} · ${recipe.portions} portion(s) de base · ${recipe.prep_minutes ?? '—'} min`, `<a class="button" href="#/nutrition/recipes/${id}/edit">Modifier</a><a class="button ghost" href="#/nutrition/recipes">Retour</a>`)}
    <div class="grid four">
      <div class="card"><div class="metric">${recipe.nutrition_complete ? formatNumber(nutrition.calories_kcal, 0) : '—'}<small>kcal · ${recipe.nutrition_complete ? 'estimation calculée' : 'données incomplètes'}</small></div></div>
      <div class="card"><div class="metric">${recipe.nutrition_complete ? formatNumber(nutrition.protein_g) : '—'}<small>protéines · grammes</small></div></div>
      <div class="card"><div class="metric">${recipe.nutrition_complete ? formatNumber(nutrition.carbs_g) : '—'}<small>glucides · grammes</small></div></div>
      <div class="card"><div class="metric">${recipe.nutrition_complete ? formatNumber(nutrition.fat_g) : '—'}<small>lipides · grammes</small></div></div>
    </div>
    <section class="card" style="margin-top:18px"><h2>Coût et garde-manger</h2><div class="grid four"><div class="card"><div class="metric">${cost.consumed_cost === null ? '—' : `${formatNumber(cost.consumed_cost, 2)} €`}<small>Coût consommé</small></div></div><div class="card"><div class="metric">${cost.basket_cost === null ? '—' : `${formatNumber(cost.basket_cost, 2)} €`}<small>Panier nécessaire</small></div></div><div class="card"><div class="metric">${cost.cost_per_portion === null ? '—' : `${formatNumber(cost.cost_per_portion, 2)} €`}<small>Coût par portion</small></div></div><div class="card"><div class="metric">${cost.unknown_prices}<small>Prix inconnus</small></div></div></div><p class="small muted">Les calculs ne déduisent pas les stocks. Les quantités restantes sont projetées après préparation.</p></section>
    <div class="grid two" style="margin-top:18px">
      <section class="card"><h2>Ingrédients</h2><div class="table-wrap"><table><thead><tr><th>Ingrédient</th><th>Quantité</th><th>Coût panier</th><th>Reste projeté</th><th>Produit</th></tr></thead><tbody>${recipe.ingredients.map((item, index) => `<tr><td>${esc(item.food_name || item.name)}${cost.items[index]?.optional ? ' · facultatif' : ''}</td><td>${formatNumber(item.scaled_quantity, 3)} ${esc(item.unit)}</td><td>${cost.items[index]?.basket_cost === null || cost.items[index]?.basket_cost === undefined ? badge('unavailable') : `${formatNumber(cost.items[index].basket_cost, 2)} €`}</td><td>${cost.items[index]?.remaining_qty ?? '—'} ${esc(cost.items[index]?.unit || item.unit)}</td><td>${esc(cost.items[index]?.selected_price?.product_name || 'Non sélectionné')}</td></tr>`).join('')}</tbody></table></div><p class="small muted">Quantités pour ${recipe.requested_portions} portion(s). Les portions sont recalculées mathématiquement.</p></section>
      <section class="card"><h2>Source et traçabilité</h2><div class="list"><div class="row"><div class="row-main"><div class="row-title">Statut de la recette</div></div>${badge(recipe.status)}</div><p class="small">${source}</p><p class="small muted">Consultée le ${formatDate(recipe.consulted_on)}</p><p class="small ${recipe.cost_complete ? 'muted' : 'danger'}">${recipe.cost_complete ? `Coût estimé : ${formatNumber(recipe.estimated_cost, 2)} €` : 'Coût incomplet ou prix inconnu'}</p>${recipe.excluded ? `<p class="danger small">Exclusions : ${esc(recipe.exclusion_reasons.join(', '))}</p>` : ''}${recipe.adaptations ? `<h3>Adaptations</h3><p class="prose small">${esc(recipe.adaptations)}</p>` : ''}</div></section>
    </div>
    <div class="grid two" style="margin-top:18px">
      <section class="card"><h2>Préparation</h2><p class="prose">${esc(recipe.instructions || 'Instructions non renseignées.')}</p></section>
      <section class="card"><h2>Conservation et substitutions</h2><p class="prose small">${esc(recipe.conservation || 'Conservation non documentée.')}</p>${recipe.substitutions ? `<h3>Substitutions</h3><p class="prose small">${esc(recipe.substitutions)}</p>` : ''}${recipe.tips ? `<h3>Astuces</h3><p class="prose small">${esc(recipe.tips)}</p>` : ''}</section>
    </div>
    <section class="card" style="margin-top:18px"><h2>Historique</h2>${history.length ? `<div class="list">${history.map(item => `<div class="row"><div class="row-main"><div class="row-title">${esc(item.action)} · ${item.portions} portion(s)</div><div class="row-sub">${formatDate(item.performed_on)}</div></div></div>`).join('')}</div>` : empty('Aucune préparation enregistrée')}</section>`;
}

async function renderRecipeForm(id = null) {
  setActive('recipes');
  const [foods, recipe, history] = await Promise.all([api('/foods'), id ? api(`/recipes/${id}`) : Promise.resolve(null), id ? api(`/recipes/${id}/history`) : Promise.resolve([])]);
  const value = recipe || {};
  app.innerHTML = `${pageHead('Nutrition', id ? 'Modifier la recette' : 'Nouvelle recette', 'Les portions sont recalculées mathématiquement. Les données manquantes restent signalées.')}
    <form class="card" data-form="recipe" ${id ? `data-id="${id}"` : ''}>
      <div class="form-grid three">${field('Nom', 'name', value.name, { required: true })}${field('Catégorie', 'category', value.category)}${field('Portions de base', 'portions', value.portions || 1, { type: 'number', min: 1, required: true })}
      ${field('Préparation (min)', 'prep_minutes', value.prep_minutes, { type: 'number', min: 0 })}${selectField('Difficulté', 'difficulty', value.difficulty || 'easy', [['easy', 'Facile'], ['medium', 'Moyenne'], ['hard', 'Difficile']])}${selectField('Statut', 'status', value.status || 'unverified', Object.entries(statusLabels))}
      ${field('URL de la source', 'source_url', value.source_url, { full: true })}${field('Date de consultation', 'consulted_on', value.consulted_on || isoToday(), { type: 'date' })}${field('Adaptations', 'adaptations', value.adaptations)}
      <label class="checkbox"><input type="checkbox" name="favorite" ${value.favorite ? 'checked' : ''}> Favorite</label></div>
      <h3 style="margin-top:22px">Ingrédients</h3><div id="ingredient-list">${(value.ingredients || []).map(item => ingredientRow(item, foods)).join('') || ingredientRow({}, foods)}</div>
      <button class="button ghost small" type="button" data-action="add-ingredient">Ajouter un ingrédient</button>
      ${textArea('Instructions', 'instructions', value.instructions)}${textArea('Conservation', 'conservation', value.conservation)}${textArea('Substitutions', 'substitutions', value.substitutions)}${textArea('Astuces culinaires', 'tips', value.tips)}
      <div class="actions" style="margin-top:18px"><button class="button" type="submit">Enregistrer</button><a class="button ghost" href="${id ? `#/nutrition/recipes/${id}/view` : '#/nutrition/recipes'}">Annuler</a></div>
    </form>
    ${id ? `<section class="card" style="margin-top:18px"><h2>Historique</h2>${history.length ? `<div class="list">${history.map(item => `<div class="row"><div class="row-main"><div class="row-title">${esc(item.action)} · ${item.portions} portion(s)</div><div class="row-sub">${formatDate(item.performed_on)}</div></div></div>`).join('')}</div>` : empty('Aucune préparation enregistrée')}</section>` : ''}`;
}

async function renderFoodForm(id) {
  setActive('stocks');
  const [food, sources] = await Promise.all([api('/foods'), api('/sources')]);
  const value = food.find(item => item.id === Number(id)) || {};
  app.innerHTML = `${pageHead('Nutrition', 'Modifier l’aliment', 'Les valeurs sont exprimées par quantité de base et restent traçables.')}
    <form class="card form-grid three" data-form="food" data-id="${id}">${field('Nom', 'name', value.name, { required: true })}${field('Catégorie', 'category', value.category)}${selectField('Unité', 'unit', value.unit || 'g', ['g', 'kg', 'ml', 'l', 'unit'])}${selectField('Statut', 'status', value.status || 'unverified', Object.entries(statusLabels))}
      ${field('Calories / base', 'calories_kcal', value.calories_kcal, { type: 'number', step: '0.1' })}${field('Protéines / base', 'protein_g', value.protein_g, { type: 'number', step: '0.1' })}${field('Glucides / base', 'carbs_g', value.carbs_g, { type: 'number', step: '0.1' })}${field('Lipides / base', 'fat_g', value.fat_g, { type: 'number', step: '0.1' })}
      ${field('Quantité de base', 'nutrient_basis_qty', value.nutrient_basis_qty || 100, { type: 'number', step: '0.1' })}${selectField('Unité de base', 'nutrient_basis_unit', value.nutrient_basis_unit || 'g', ['g', 'kg', 'ml', 'l', 'unit'])}${selectField('Source', 'source_id', value.source_id || '', [['', 'Aucune'], ...sources.map(source => [source.id, source.name])])}
      ${field('URL image', 'image_url', value.image_url, { full: true })}${field('Source image', 'image_source_url', value.image_source_url)}${field('Licence image', 'image_license', value.image_license)}${field('Date image', 'image_consulted_on', value.image_consulted_on, { type: 'date' })}${selectField('Statut image', 'image_status', value.image_status || '', [['', 'Non renseigné'], ...Object.entries(statusLabels)])}
      <label class="checkbox"><input type="checkbox" name="excluded" ${value.excluded ? 'checked' : ''}> Exclure cet aliment</label>${field('Raison de l’exclusion', 'exclusion_reason', value.exclusion_reason)}<div class="full actions"><button class="button" type="submit">Enregistrer</button><a class="button ghost" href="#/nutrition/stocks">Annuler</a></div></div></form>`;
}

async function renderFoodsAndStocks() {
  setActive('stocks');
  const [foods, lots] = await Promise.all([api('/foods'), api('/stocks')]);
  app.innerHTML = `${pageHead('Nutrition', 'Stocks', 'Réfrigérateur, placards et congélateur. Les mouvements sont historisés.', '<a class="button ghost" href="#/nutrition/recipes">Recettes</a>')}
    <div class="grid two">
      <section class="card"><h2>Ajouter un lot</h2><form data-form="lot" class="form-grid">${selectField('Aliment', 'food_id', foods[0]?.id || '', foods.map(food => [food.id, food.name]), true)}${field('Quantité', 'quantity', '', { type: 'number', min: 0, step: '0.001', required: true })}${selectField('Unité', 'unit', 'g', ['g', 'kg', 'ml', 'l', 'unit'])}${selectField('Emplacement', 'location', 'cupboard', Object.entries(locationLabels))}${field("Date d'achat", 'purchase_date', '', { type: 'date' })}${field('Péremption', 'expiry_date', '', { type: 'date' })}${field('Prix payé', 'purchase_price', '', { type: 'number', min: 0, step: '0.01' })}<div class="full"><button class="button" type="submit">Ajouter le lot</button></div></form></section>
      <section class="card"><h2>Aliments</h2>${foods.length ? `<div class="list">${foods.map(food => `<div class="row"><div class="row-main"><div class="row-title">${esc(food.name)}</div><div class="row-sub">${food.excluded ? `Exclu : ${esc(food.exclusion_reason)}` : `${formatNumber(food.calories_kcal)} kcal / ${food.nutrient_basis_qty} ${food.nutrient_basis_unit}`}</div></div><a class="button ghost small" href="#/nutrition/foods/${food.id}">Modifier</a>${badge(food.status)}</div>`).join('')}</div>` : empty('Aucun aliment nutritionnel')}</section>
    </div>
    <section class="card" style="margin-top:18px"><h2>Lots et mouvements</h2>${lots.length ? `<div class="table-wrap"><table><thead><tr><th>Aliment</th><th>Quantité</th><th>Emplacement</th><th>Péremption</th><th>Actions</th></tr></thead><tbody>${lots.map(lot => `<tr><td>${esc(lot.food_name)}</td><td>${formatNumber(lot.quantity, 3)} ${esc(lot.unit)}</td><td>${esc(locationLabels[lot.location])}</td><td class="${lot.expiry_date && lot.expiry_date <= isoToday() ? 'danger' : ''}">${formatDate(lot.expiry_date)}</td><td><details><summary class="small">Mouvement</summary><form data-form="movement" data-id="${lot.id}" class="form-grid" style="margin-top:10px">${selectField('Type', 'movement_type', 'adjustment', ['purchase', 'consumption', 'adjustment', 'return'])}${field('Delta', 'quantity_delta', '', { type: 'number', step: '0.001', required: true })}${field('Note', 'note', '', { full: true })}<div class="full"><button class="button small" type="submit">Enregistrer</button></div></form></details>${lot.quantity === 0 ? `<button class="button danger small" type="button" data-action="delete-lot" data-id="${lot.id}">Supprimer</button>` : ''}</td></tr>`).join('')}</tbody></table></div>` : empty('Aucun lot en stock')}</section>`;
}

async function renderMenu() {
  setActive('menu');
  const { params } = parseHash();
  const week = params.get('week') || currentWeek();
  const [menu, recipes] = await Promise.all([api(`/menu?week_start=${week}`), api('/recipes')]);
  app.innerHTML = `${pageHead('Nutrition', 'Menus hebdomadaires', 'Quatre modes, sans adaptation automatique des repas en fonction du sport.')}
    <section class="card"><form data-form="menu-week" class="form-grid three">${field('Semaine du', 'week_start', week, { type: 'date', required: true })}${selectField('Mode', 'mode', menu.mode, [['automatic', 'Automatique'], ['manual', 'Manuel'], ['semi_automatic', 'Semi-automatique'], ['free', 'Libre']])}<div class="actions" style="align-self:end"><button class="button" type="submit">Enregistrer le mode</button><button class="button ghost" type="button" data-action="generate-menu" data-week="${week}">Générer</button></div></form></section>
    <section class="card" style="margin-top:18px"><h2>Créneaux</h2><form data-form="slot" data-week="${week}" class="form-grid three"><div class="full actions"><button class="button ghost small" type="button" data-action="preset-slot" data-key="breakfast" data-label="Petit-déjeuner" data-time="08:00">Petit-déjeuner</button><button class="button ghost small" type="button" data-action="preset-slot" data-key="lunch" data-label="Déjeuner" data-time="12:30">Déjeuner</button><button class="button ghost small" type="button" data-action="preset-slot" data-key="dinner" data-label="Dîner" data-time="20:00">Dîner</button><button class="button ghost small" type="button" data-action="preset-slot" data-key="snack" data-label="Collation" data-time="17:00">Collation</button></div>${field('Jour', 'day_of_week', '0', { type: 'number', min: 0, max: 6 })}${field('Clé', 'slot_key', 'meal', { required: true })}${field('Libellé', 'label', 'Repas', { required: true })}${field('Horaire', 'time', '', { type: 'time' })}<label class="checkbox"><input type="checkbox" name="enabled" checked> Actif</label><div><button class="button small" type="submit">Ajouter le créneau</button></div></form>
      ${menu.slots.length ? `<div class="list" style="margin-top:18px">${menu.slots.map(slot => `<div class="row"><div class="row-main"><div class="row-title">${esc(dayNames[slot.day_of_week])} · ${esc(slot.label)} ${esc(slot.time || '')}</div><div class="row-sub">${slot.recipe ? esc(slot.recipe.name) : 'Aucun repas'} ${slot.item?.validated ? '· Validé' : ''}</div></div><form data-form="menu-item" data-id="${slot.item?.id || ''}" class="actions">${slot.item ? `<select name="recipe_id">${recipes.map(recipe => `<option value="${recipe.id}" ${recipe.id === slot.item.recipe_id ? 'selected' : ''}>${esc(recipe.name)}</option>`).join('')}</select><input name="portions" type="number" min="1" value="${slot.item.portions}" style="width:80px"><button class="button ghost small" type="submit">Choisir</button><button class="button small" type="button" data-action="validate-meal" data-id="${slot.item.id}">Valider</button>` : '<span class="muted small">Non planifié</span>'}</form><button class="button ghost small" type="button" data-action="toggle-slot" data-id="${slot.id}" data-day="${slot.day_of_week}" data-key="${esc(slot.slot_key)}" data-label="${esc(slot.label)}" data-time="${esc(slot.time || '')}" data-enabled="${slot.enabled ? 0 : 1}">${slot.enabled ? 'Désactiver' : 'Activer'}</button><button class="button danger small" type="button" data-action="delete-slot" data-id="${slot.id}">Retirer</button></div>`).join('')}</div>` : empty('Ajoutez des créneaux pour configurer vos repas')}</section>`;
}

async function renderShopping() {
  setActive('shopping');
  const { params } = parseHash();
  const week = params.get('week') || currentWeek();
  const [shopping, foods] = await Promise.all([api(`/shopping/optimized?week_start=${week}`), api('/foods')]);
  const checkedFoods = new Set(shopping.checks.filter(item => item.checked).map(item => item.food_id));
  app.innerHTML = `${pageHead('Nutrition', 'Courses', 'Les stocks sont déduits. Les prix inconnus ne sont jamais inventés.', `<button class="button ghost" data-action="save-shopping-list" data-week="${week}">Enregistrer le panier</button><a class="button ghost" href="#/nutrition/menu?week=${week}">Modifier le menu</a>`)}
    <div class="grid four"><div class="card"><div class="metric">${shopping.basket_cost === null ? `${formatNumber(shopping.estimated_spend, 2)} €*` : `${formatNumber(shopping.basket_cost, 2)} €`}<small>Panier nécessaire${shopping.basket_cost === null ? ' · total connu' : ''}</small></div></div><div class="card"><div class="metric">${shopping.unknown_prices}<small>Prix inconnus</small></div></div><div class="card"><div class="metric">${formatNumber(shopping.consumed_cost, 2)} €<small>Coût consommé · ${shopping.average_cost_per_portion === null ? '—' : `${formatNumber(shopping.average_cost_per_portion, 2)} € / portion`}</small></div></div><div class="card"><div class="metric">${formatNumber(shopping.stock_value, 2)} €<small>Valeur du stock restant</small></div></div></div>
    <section class="card" style="margin-top:18px"><h2>Liste de courses · ${formatDate(week)}</h2>${shopping.items.length ? `<div class="table-wrap"><table><thead><tr><th>Produit</th><th>Besoin</th><th>Stock</th><th>Reste projeté</th><th>À acheter</th><th>Coût</th></tr></thead><tbody>${shopping.items.map(item => `<tr><td>${item.food_id ? `<label class="checkbox"><input type="checkbox" data-shopping-check data-week="${week}" data-food-id="${item.food_id}" ${checkedFoods.has(item.food_id) ? 'checked' : ''}> ${esc(item.name)}</label>` : esc(item.name)}</td><td>${formatNumber(item.needed, 3)} ${esc(item.unit)}</td><td>${formatNumber(item.in_stock, 3)} ${esc(item.unit)}</td><td>${item.remaining_qty === null ? '—' : `${formatNumber(item.remaining_qty, 3)} ${esc(item.unit)}`}</td><td>${item.packages !== null ? `${item.packages} format(s)` : `${formatNumber(item.to_buy, 3)} ${esc(item.unit)}`}</td><td>${item.estimated_cost === null ? badge('unavailable') : `${formatNumber(item.estimated_cost, 2)} €`}${item.food_id && item.product_options?.length ? `<select data-product-select data-food-id="${item.food_id}" aria-label="Produit recommandé"><option value="">Automatique</option>${item.product_options.map(option => `<option value="${option.id}" ${item.selected_price_id === option.id ? 'selected' : ''}>${esc(option.product_name)} · ${formatNumber(option.package_price, 2)} € / ${option.format_qty} ${esc(option.format_unit)}</option>`).join('')}</select>` : ''}${item.alternatives?.length ? `<details class="details"><summary>Alternatives</summary>${item.alternatives.map(alternative => `<div class="row-sub">${esc(alternative.product_name)} · ${formatNumber(alternative.package_price, 2)} € · ${formatNumber(alternative.unit_price, 2)} € / ${esc(item.unit)} · <a href="${esc(alternative.source_url)}" target="_blank" rel="noopener noreferrer">source</a></div>`).join('')}</details>` : ''}</td></tr>`).join('')}</tbody></table></div>` : empty('Le menu ne contient aucun ingrédient')}</section>
    <details class="card details"><summary>Ajouter un prix sourcé</summary><form data-form="price" class="form-grid" style="margin-top:18px">${selectField('Aliment', 'food_id', foods[0]?.id || '', foods.map(food => [food.id, food.name]))}${field('Produit précis', 'product_name', '', { required: true })}${field('Marque', 'brand')}${field('Format', 'format_qty', '', { type: 'number', step: '0.001' })}${selectField('Unité du format', 'format_unit', 'g', ['g', 'kg', 'ml', 'l', 'unit'])}${field('Prix du format', 'package_price', '', { type: 'number', min: 0, step: '0.01', required: true })}${field('URL de la source', 'source_url', '', { required: true })}${field('Date de consultation', 'consulted_on', isoToday(), { type: 'date', required: true })}${selectField('Statut', 'status', 'verified', Object.entries(statusLabels))}${field('Devise', 'currency', 'EUR')}${field('Code postal / zone', 'postal_code')}${selectField('Disponibilité', 'availability', 'unknown', [['available', 'Disponible'], ['unavailable', 'Indisponible'], ['unknown', 'Inconnue']])}${field('Prix promotionnel', 'promo_price', '', { type: 'number', min: 0, step: '0.01' })}${field('Valide du', 'valid_from', '', { type: 'date' })}${field('Valide jusqu’au', 'valid_to', '', { type: 'date' })}<div class="full"><button class="button" type="submit">Enregistrer le prix</button></div></form></details>
    <details class="card details"><summary>Importer un fichier local CSV/JSON</summary>
      <form data-form="mercadona-import" class="form-grid" style="margin-top:18px">
        <p class="small muted full">Aucune connexion réseau. Les aliments doivent déjà exister dans l’application.</p>
        <div class="field full"><label for="mercadona-file">Fichier CSV ou JSON</label><input id="mercadona-file" name="file" type="file" accept=".csv,.json" required></div>
        ${field('Source URL par défaut', 'source_url', '', { full: true })}
        ${field('Date de consultation par défaut', 'consulted_on', isoToday(), { type: 'date' })}
        ${selectField('Statut par défaut', 'status', 'partial', Object.entries(statusLabels))}
        <div class="full"><button class="button" type="submit">Importer localement</button></div>
      </form>
      <p class="small muted">Colonnes CSV : <code>food, product_name, brand, format_qty, format_unit, package_price, source_url, consulted_on, status</code>. Le JSON accepte un tableau ou une clé <code>prices</code>. Les valeurs de ligne sont prioritaires sur les valeurs par défaut.</p>
    </details>`;
}

async function renderBatch() {
  setActive('batch');
  const [recipes, sessions] = await Promise.all([api('/recipes'), api('/batch-sessions')]);
  app.innerHTML = `${pageHead('Nutrition', 'Batch cooking', 'Choisissez les jours, le temps disponible et les recettes à préparer.')}
    <div class="grid two"><section class="card"><h2>Nouvelle session</h2><form data-form="batch" class="form-grid">${field('Date', 'session_date', isoToday(), { type: 'date', required: true })}${field('Temps disponible (min)', 'available_minutes', 60, { type: 'number', min: 1, required: true })}${field('Portions', 'portions', 1, { type: 'number', min: 1 })}${textArea('Notes', 'notes')}<div class="full"><strong>Recettes</strong><div class="list" style="margin-top:10px">${recipes.map(recipe => `<label class="checkbox"><input type="checkbox" name="recipe_ids" value="${recipe.id}"> ${esc(recipe.name)} · ${recipe.prep_minutes ?? '—'} min</label>`).join('')}</div></div><div class="full actions"><button class="button" type="submit">Créer la session</button><button class="button ghost" type="button" data-action="optimize-batch">Optimiser avec ces recettes</button></div></form></section>
    <section class="card"><h2>Sessions</h2>${sessions.length ? `<div class="list">${sessions.map(session => `<div class="row"><div class="row-main"><div class="row-title">${formatDate(session.session_date)}</div><div class="row-sub">${session.available_minutes} min · ${esc(session.recipes.map(recipe => recipe.name).join(', '))}</div></div></div>`).join('')}</div>` : empty('Aucune session')}</section></div>`;
}

async function renderSport() {
  setActive('sport');
  const [bootstrap, equipment, workouts] = await Promise.all([api('/bootstrap'), api('/equipment'), api('/workouts')]);
  app.innerHTML = `${pageHead('Sport', 'Entraînement', `Programmes progressifs compatibles avec votre kit de ${formatNumber(bootstrap.sport_settings.total_kit_kg, 1)} kg au total.`)}
    <div class="grid four"><div class="card"><div class="metric">${formatNumber(equipment.summary.recorded_total_kg, 1)} kg<small>Matériel configuré</small></div></div><div class="card"><div class="metric">${bootstrap.counts.exercises}<small>Exercices sourcés</small></div></div><div class="card"><div class="metric">${bootstrap.counts.programs}<small>Programmes</small></div></div><div class="card"><div class="metric">${workouts.length}<small>Séances</small></div></div></div>
    <div class="grid three" style="margin-top:18px"><section class="card"><h2>Prochaine action</h2><p class="muted">Ouvrez une séance pour afficher les médias, les instructions, les séries et le chronomètre de repos.</p><a class="button" href="#/sport/session">Ouvrir la séance</a></section><section class="card"><h2>Matériel</h2><p class="muted">${esc(equipment.summary.configured_kinds.join(', ') || 'Aucun équipement configuré')}</p><a class="button ghost small" href="#/sport/equipment">Configurer le kit</a></section><section class="card"><h2>Suivi physique</h2><p class="muted">Mensurations et photos locales, sans pesée obligatoire.</p><a class="button ghost small" href="#/sport/metrics">Ouvrir le suivi</a></section></div>`;
}

async function renderExercises() {
  setActive('exercises');
  const { params } = parseHash();
  const query = params.get('q') || '';
  const exercises = await api(`/exercises${query ? `?q=${encodeURIComponent(query)}` : ''}`);
  app.innerHTML = `${pageHead('Sport', 'Bibliothèque d’exercices', 'Textes Unlicense et illustrations CC0. Les médias incertains sont exclus.', '<a class="button ghost" href="#/sport/exercises/new">Nouvel exercice</a><button class="button ghost" data-action="import-exercises">Importer les textes compatibles</button>')}
    <form data-form="exercise-search" class="card"><div class="actions"><input name="q" value="${esc(query)}" placeholder="Rechercher un exercice" style="max-width:420px"><button class="button ghost" type="submit">Rechercher</button></div></form>
    ${exercises.length ? `<div class="grid two" style="margin-top:18px">${exercises.map(exercise => `<article class="card"><div class="actions" style="justify-content:space-between"><h2>${esc(exercise.name)}</h2>${badge(exercise.status)}</div><p class="muted">${esc(exercise.equipment)} · ${esc(exercise.level || 'niveau non renseigné')} · ${esc((exercise.primary_muscles || []).join(', '))}</p>
      ${exercise.media.length ? `<div class="exercise-media">${exercise.media.map(media => mediaFigure(media, exercise.name)).join('')}</div>` : '<p class="small danger">Média indisponible : description technique fournie, aucun média inventé.</p>'}
      <details class="details"><summary>Instructions et muscles</summary><ol>${(exercise.instructions || []).map(instruction => `<li>${esc(instruction)}</li>`).join('')}</ol><p class="small muted">Secondaires : ${esc((exercise.secondary_muscles || []).join(', ') || 'non renseignés')}</p>${(exercise.common_errors || []).length ? `<p class="small">Erreurs fréquentes : ${esc(exercise.common_errors.join(' ; '))}</p>` : ''}</details>
      <p class="tiny muted">${esc(exercise.media[0]?.attribution || 'Source : Free Exercise DB, Unlicense')}</p><a class="button ghost small" href="#/sport/exercises/${exercise.id}">Modifier</a></article>`).join('')}</div>` : empty('Aucun exercice ne correspond à la recherche')}`;
}

async function renderPrograms(programId = null) {
  setActive('programs');
  if (programId) {
    const program = await api(`/programs/${programId}`);
    app.innerHTML = `${pageHead('Sport', program.name, `${program.weeks} semaines · ${program.days_per_week} séances · ${program.session_minutes} min`, `<a class="button ghost" href="#/sport/programs">Tous les programmes</a>`)}
      ${program.days.map(day => `<section class="card" style="margin-bottom:14px"><div class="actions" style="justify-content:space-between"><h2>Semaine ${day.week_number} · ${esc(day.name)}</h2><button class="button small" data-action="start-workout" data-id="${day.id}">Commencer</button></div><p class="muted">${esc(dayNames[day.day_of_week])} · ${day.duration_minutes} min</p><div class="table-wrap"><table><thead><tr><th>Exercice</th><th>Séries</th><th>Répétitions / durée</th><th>Repos</th><th>Charge</th></tr></thead><tbody>${day.exercises.map(exercise => `<tr><td>${esc(exercise.name)}<div class="row-sub">${esc(exercise.equipment)}</div></td><td>${exercise.sets}</td><td>${exercise.reps_min}–${exercise.reps_max}${exercise.tempo === 'maintien' ? ' s' : ''}</td><td>${exercise.rest_seconds ?? '—'} s</td><td>${exercise.load_kg ?? 'À déterminer'}</td></tr>`).join('')}</tbody></table></div><details class="details"><summary>Personnaliser ce jour</summary><form data-form="program-day" data-id="${day.id}" class="form-grid three" style="margin-top:12px">${selectField('Jour', 'day_of_week', day.day_of_week, dayNames.map((name, index) => [index, name]))}${field('Nom', 'name', day.name, { required: true })}${field('Durée (min)', 'duration_minutes', day.duration_minutes, { type: 'number', min: 20, max: 120 })}<div class="full"><button class="button ghost small" type="submit">Enregistrer le jour</button></div></form></details></section>`).join('')}`;
    return;
  }
  const [programs, exercises] = await Promise.all([api('/programs'), api('/exercises')]);
  app.innerHTML = `${pageHead('Sport', 'Programmes', 'Full Body ou Upper/Lower, sur une progression minimale de 12 semaines.')}
    <div class="grid two"><section class="card"><h2>Créer un programme</h2><form data-form="program" class="form-grid">${field('Nom', 'name', 'Programme 12 semaines', { required: true })}${selectField('Organisation', 'organization', 'full_body', [['full_body', 'Full Body'], ['upper_lower', 'Upper / Lower']])}${field('Semaines', 'weeks', 12, { type: 'number', min: 4, max: 52 })}${field('Séances / semaine', 'days_per_week', 3, { type: 'number', min: 3, max: 4 })}${field('Durée (min)', 'session_minutes', 45, { type: 'number', min: 20, max: 120 })}${selectField('Niveau', 'level', 'beginner', [['beginner', 'Débutant'], ['intermediate', 'Intermédiaire'], ['advanced', 'Avancé']])}<div class="full"><button class="button" type="submit">Générer le programme</button></div></form></section>
    <section class="card"><h2>Programmes existants</h2>${programs.length ? `<div class="list">${programs.map(program => `<div class="row"><div class="row-main"><div class="row-title">${esc(program.name)}</div><div class="row-sub">${esc(program.organization)} · ${program.days} jours</div></div><a class="button ghost small" href="#/sport/programs/${program.id}">Ouvrir</a></div>`).join('')}</div>` : empty('Aucun programme')}<p class="small muted">${exercises.length} exercices disponibles dans la bibliothèque.</p></section></div>`;
}

async function renderExerciseForm(id = null) {
  setActive('exercises');
  const [sources, exercise] = await Promise.all([api('/sources'), id ? api(`/exercises/${id}`) : Promise.resolve(null)]);
  const value = exercise || {};
  app.innerHTML = `${pageHead('Sport', id ? 'Modifier l’exercice' : 'Nouvel exercice', 'Les champs non sourcés restent explicitement non renseignés.')}
    <form class="card" data-form="exercise" ${id ? `data-id="${id}"` : ''}><div class="form-grid three">
      ${field('Nom', 'name', value.name, { required: true })}${field('Identifiant externe', 'external_id', value.external_id)}${field('Matériel', 'equipment', value.equipment || 'bodyweight')}
      ${selectField('Niveau', 'level', value.level || 'beginner', [['beginner', 'Débutant'], ['intermediate', 'Intermédiaire'], ['advanced', 'Avancé']])}${field('Force', 'force', value.force)}${field('Catégorie', 'category', value.category)}
      ${selectField('Source', 'source_id', value.source_id || '', [['', 'Aucune'], ...sources.map(source => [source.id, source.name])])}${selectField('Statut', 'status', value.status || 'unverified', Object.entries(statusLabels))}${field('Tempo', 'tempo', value.tempo)}${field('Repos (s)', 'rest_seconds', value.rest_seconds, { type: 'number', min: 0 })}
      ${textArea('Muscles principaux (un par ligne)', 'primary_muscles', (value.primary_muscles || []).join('\n'))}${textArea('Muscles secondaires (un par ligne)', 'secondary_muscles', (value.secondary_muscles || []).join('\n'))}
      ${textArea('Instructions (une par ligne)', 'instructions', (value.instructions || []).join('\n'))}${textArea('Erreurs fréquentes (une par ligne)', 'common_errors', (value.common_errors || []).join('\n'))}
      ${textArea('Variantes faciles (une par ligne)', 'easier_variants', (value.easier_variants || []).join('\n'))}${textArea('Variantes difficiles (une par ligne)', 'harder_variants', (value.harder_variants || []).join('\n'))}
      <div class="full actions"><button class="button" type="submit">Enregistrer</button><a class="button ghost" href="#/sport/exercises">Annuler</a></div></div></form>
    ${id ? `<section class="card" style="margin-top:18px"><h2>Médias</h2><div class="list">${(value.media || []).map(media => `<div class="row"><div class="row-main"><div class="row-title">${esc(media.kind)} · ${esc(media.path || media.url)}</div><div class="row-sub">${esc(media.license)} · ${esc(media.attribution || '')}</div></div>${badge(media.status)}</div>`).join('')}</div>
      <form data-form="media" data-id="${id}" class="form-grid" style="margin-top:18px">${selectField('Type', 'kind', 'image', ['image', 'gif', 'video'])}${field('Chemin local', 'path')}${field('URL', 'url')}${field('Licence', 'license', '', { required: true })}${field('URL de la source', 'source_url', '', { required: true })}${field('Attribution', 'attribution')}${selectField('Statut', 'status', 'unverified', Object.entries(statusLabels))}<div class="full"><button class="button ghost" type="submit">Ajouter le média validé</button></div></form></section>` : ''}`;
}

let restInterval = null;
function startRest(seconds) {
  if (!seconds) return;
  clearInterval(restInterval);
  let remaining = Number(seconds);
  const render = () => {
    const container = document.getElementById('rest-timer');
    if (!container) { clearInterval(restInterval); return; }
    container.innerHTML = `<span>Repos</span><strong id="rest-value">${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, '0')}</strong><button class="button ghost small" data-action="stop-rest">Fermer</button>`;
    if (remaining <= 0) { clearInterval(restInterval); container.innerHTML = '<span>Repos terminé</span><button class="button small" data-action="stop-rest">Fermer</button>'; }
    remaining -= 1;
  };
  render();
  restInterval = setInterval(render, 1000);
}

async function renderSession(workoutId = null) {
  setActive('session');
  if (!workoutId) {
    const [workouts, programs] = await Promise.all([api('/workouts'), api('/programs')]);
    const active = workouts.filter(workout => ['active', 'paused'].includes(workout.status));
    app.innerHTML = `${pageHead('Sport', 'Séance interactive', 'Interface tactile pour les séries, les charges et le repos.')}
      <section class="card"><h2>Reprendre une séance</h2>${active.length ? `<div class="list">${active.map(workout => `<div class="row"><div class="row-main"><div class="row-title">Séance #${workout.id}</div><div class="row-sub">${esc(workout.status)} · ${formatDate(workout.started_at)}</div></div><a class="button" href="#/sport/session/${workout.id}">Reprendre</a></div>`).join('')}</div>` : empty('Aucune séance active')}</section>
      <section class="card" style="margin-top:18px"><h2>Démarrer depuis un programme</h2>${programs.length ? `<div class="list">${programs.map(program => `<div class="row"><div class="row-main"><div class="row-title">${esc(program.name)}</div><div class="row-sub">${program.days} jours programmés</div></div><a class="button ghost small" href="#/sport/programs/${program.id}">Choisir un jour</a></div>`).join('')}</div>` : empty('Créez d’abord un programme')}</section>`;
    return;
  }
  const [workout, availableExercises] = await Promise.all([api(`/workouts/${workoutId}`), api('/exercises')]);
  const progressionMap = {};
  if (workout.exercises?.length) {
    const progressions = await Promise.all(workout.exercises.map(exercise => api(`/progressions/${exercise.exercise_id}?reps_min=${exercise.reps_min}&reps_max=${exercise.reps_max}`).catch(() => null)));
    progressions.forEach((progression, index) => { progressionMap[workout.exercises[index].id] = progression; });
  }
  const sessionActions = workout.status === 'finished' ? '' : `<button class="button ghost small" data-action="workout-status" data-id="${workout.id}" data-status="${workout.status === 'paused' ? 'active' : 'paused'}">${workout.status === 'paused' ? 'Reprendre' : 'Mettre en pause'}</button><button class="button small" data-action="workout-status" data-id="${workout.id}" data-status="finished">Terminer</button>`;
  app.innerHTML = `${pageHead('Sport', `Séance #${workout.id}`, `${esc(workout.status)} · ${formatDate(workout.started_at)}`, sessionActions)}
    ${workout.exercises?.length ? `<div class="grid two">${workout.exercises.map(exercise => {
      const progression = progressionMap[exercise.id];
      const requiresExternalLoad = (exercise.equipment || '').split(',').some(item => item && !['bodyweight', 'pull-up-bar'].includes(item));
      const recommendedLoad = progression?.weight_kg;
      const chargeText = recommendedLoad === null || recommendedLoad === undefined ? 'à déterminer' : `${formatNumber(recommendedLoad)} kg`;
      const defaultLoad = recommendedLoad ?? exercise.load_kg ?? (requiresExternalLoad ? '' : 0);
      return `<article class="card session-card"><h2>${esc(exercise.name)}</h2><p class="muted">${exercise.sets} séries · ${exercise.reps_min}–${exercise.reps_max} ${exercise.tempo === 'maintien' ? 'secondes' : 'répétitions'} · Repos ${exercise.rest_seconds ?? '—'} s</p>
        ${exercise.media?.length ? `<div class="exercise-media">${exercise.media.map(media => mediaFigure(media, exercise.name)).join('')}</div>` : '<p class="small danger">Média indisponible</p>'}
        <p class="small muted">Muscles : ${esc((exercise.primary_muscles || []).join(', '))} · Tempo : ${esc(exercise.exercise_tempo || exercise.tempo || 'non renseigné')}</p>
        <p class="small accent">Charge conseillée : ${chargeText} ${progression ? `· ${esc(progression.reason)}` : ''}</p>
        <details class="details"><summary>Instructions</summary><ol>${(exercise.instructions || []).map(instruction => `<li>${esc(instruction)}</li>`).join('')}</ol></details>
        <form data-form="workout-set" data-id="${workout.id}" class="form-grid" style="margin-top:16px"><input type="hidden" name="program_exercise_id" value="${exercise.id}"><input type="hidden" name="exercise_id" value="${exercise.exercise_id}"><input type="hidden" name="set_number" value="${workout.sets.filter(set => set.exercise_id === exercise.exercise_id).length + 1}"><input type="hidden" name="prescribed_reps" value="${exercise.reps_max}">${field('Répétitions réelles', 'actual_reps', exercise.reps_max, { type: 'number', min: 0, required: true })}${field('Charge totale (kg)', 'weight_kg', defaultLoad, { type: 'number', min: 0, step: '0.5', required: requiresExternalLoad })}${field('RPE', 'rpe', '', { type: 'number', min: 1, max: 10, step: '0.5' })}${field('Qualité / 5', 'quality', '', { type: 'number', min: 1, max: 5 })}${field('Repos (s)', 'rest_seconds', exercise.rest_seconds || 90, { type: 'number', min: 0 })}<div class="full"><button class="button" type="submit">Enregistrer la série</button></div></form></article>`;
    }).join('')}</div>` : `<section class="card"><h2>Ajouter une série libre</h2><form data-form="workout-set" data-id="${workout.id}" class="form-grid">${selectField('Exercice', 'exercise_id', availableExercises[0]?.id || '', availableExercises.map(exercise => [exercise.id, exercise.name]), true)}<input type="hidden" name="set_number" value="${workout.sets.length + 1}">${field('Répétitions réelles', 'actual_reps', 10, { type: 'number', min: 0, required: true })}${field('Charge totale (kg)', 'weight_kg', 0, { type: 'number', min: 0, step: '0.5' })}${field('RPE', 'rpe', '', { type: 'number', min: 1, max: 10, step: '0.5' })}${field('Qualité / 5', 'quality', '', { type: 'number', min: 1, max: 5 })}${field('Repos (s)', 'rest_seconds', 90, { type: 'number', min: 0 })}<div class="full"><button class="button" type="submit">Enregistrer la série</button></div></form></section>`}
    <div id="rest-timer"></div>`;
  const lastSet = workout.sets?.at(-1);
  if (lastSet?.rest_seconds) startRest(lastSet.rest_seconds);
}

async function renderHistory() {
  setActive('history');
  const { params } = parseHash();
  const [workouts, exercises] = await Promise.all([api('/workouts'), api('/exercises')]);
  const points = workouts.slice().reverse().map(workout => ({ label: formatDate(workout.started_at), value: workout.stats.volume_kg }));
  const selectedExerciseId = Number(params.get('exercise')) || exercises[0]?.id || null;
  const selectedExercise = exercises.find(exercise => exercise.id === selectedExerciseId);
  const selectedWorkouts = workouts.slice().reverse().map(workout => ({
    label: formatDate(workout.started_at),
    sets: workout.sets.filter(set => set.exercise_id === selectedExerciseId),
  })).filter(item => item.sets.length);
  const volumePoints = selectedWorkouts.map(item => ({ label: item.label, value: item.sets.reduce((total, set) => total + set.actual_reps * set.weight_kg, 0) }));
  const repetitionPoints = selectedWorkouts.map(item => ({ label: item.label, value: item.sets.reduce((total, set) => total + set.actual_reps, 0) }));
  app.innerHTML = `${pageHead('Sport', 'Historique', 'Charges, répétitions et volume sont des indicateurs calculés, pas des mesures physiologiques.')}
    <section class="card"><h2>Volume d’entraînement</h2>${chart(points, 'Volume en kilogrammes')}</section>
    <section class="card" style="margin-top:18px"><h2>Progression par exercice</h2>${exercises.length ? `<form data-form="history-filter" class="form-grid" style="margin-bottom:18px">${selectField('Exercice', 'exercise_id', selectedExerciseId, exercises.map(exercise => [exercise.id, exercise.name]))}<div class="actions" style="align-self:end"><button class="button ghost" type="submit">Afficher</button></div></form><h3>${esc(selectedExercise?.name || 'Exercice')}</h3><div class="grid two"><section><h3>Volume</h3>${chart(volumePoints, 'Volume de l’exercice en kilogrammes')}</section><section><h3>Répétitions</h3>${chart(repetitionPoints, 'Répétitions de l’exercice')}</section></div>` : empty('Aucun exercice disponible')}</section>
    <section class="card" style="margin-top:18px"><h2>Séances</h2>${workouts.length ? `<div class="list">${workouts.map(workout => `<div class="row"><div class="row-main"><div class="row-title">Séance #${workout.id} · ${formatDate(workout.started_at)}</div><div class="row-sub">${workout.stats.sets} séries · ${workout.stats.repetitions} répétitions · ${formatNumber(workout.stats.volume_kg, 0)} kg · RPE ${formatNumber(workout.stats.average_rpe)}</div></div>${badge(workout.status)}</div>`).join('')}</div>` : empty('Aucune séance')}</section>`;
}

async function renderMetrics() {
  setActive('metrics');
  const metrics = await api('/metrics');
  app.innerHTML = `${pageHead('Sport', 'Suivi physique facultatif', 'La pesée n’est pas obligatoire. Photos et mensurations restent locales.')}
    <div class="grid two"><section class="card"><h2>Nouvelle mesure</h2><form data-form="metrics" class="form-grid">${field('Date', 'measured_on', isoToday(), { type: 'date', required: true })}${field('Poids (facultatif)', 'weight_kg', '', { type: 'number', step: '0.1' })}${field('Tour de taille', 'waist_cm', '', { type: 'number', step: '0.1' })}${field('Tour de poitrine', 'chest_cm', '', { type: 'number', step: '0.1' })}${field('Tour de hanches', 'hips_cm', '', { type: 'number', step: '0.1' })}${field('Tour de bras', 'arm_cm', '', { type: 'number', step: '0.1' })}${field('Tour de cuisse', 'thigh_cm', '', { type: 'number', step: '0.1' })}${textArea('Notes', 'notes')}<div class="full"><button class="button" type="submit">Enregistrer</button></div></form></section>
    <section class="card"><h2>Mesures</h2>${metrics.length ? `<div class="list">${metrics.map(metric => `<div class="row"><div class="row-main"><div class="row-title">${formatDate(metric.measured_on)}</div><div class="row-sub">Taille ${formatNumber(metric.waist_cm)} cm · Poitrine ${formatNumber(metric.chest_cm)} cm · Hanches ${formatNumber(metric.hips_cm)} cm</div>${metric.photos.map(photo => `<a href="${esc(photo.url || `/api/files/${photo.path}`)}" target="_blank" rel="noopener"><img src="${esc(photo.url || `/api/files/${photo.path}`)}" alt="Photo locale" style="max-width:120px;border-radius:10px;margin-top:8px"></a>`).join('')}</div></div>`).join('')}</div>` : empty('Aucune mesure')}<form data-form="photo" class="form-grid" style="margin-top:18px">${selectField('Mesure', 'metric_id', metrics[0]?.id || '', metrics.map(metric => [metric.id, formatDate(metric.measured_on)]))}<div class="field full"><label for="photo-file">Photo locale</label><input id="photo-file" name="file" type="file" accept="image/jpeg,image/png,image/webp" required></div><div class="full"><button class="button ghost" type="submit">Ajouter la photo</button></div></form></section></div>`;
}

async function renderEquipment() {
  setActive('equipment');
  const data = await api('/equipment');
  app.innerHTML = `${pageHead('Sport', 'Matériel', `Le kit total ne doit pas dépasser ${formatNumber(data.summary.declared_total_kit_kg, 1)} kg. Les charges impossibles sont refusées.`)}
    <div class="grid two"><section class="card"><h2>Ajouter un élément</h2><form data-form="equipment" class="form-grid">${field('Nom', 'name', '', { required: true })}${selectField('Type', 'kind', 'dumbbell', ['barbell', 'dumbbell', 'kettlebell', 'plate', 'pull-up-bar', 'bodyweight'])}${field('Poids unitaire (kg)', 'unit_weight_kg', '', { type: 'number', min: 0, step: '0.5' })}${field('Quantité', 'quantity', 1, { type: 'number', min: 1 })}${textArea('Notes', 'notes')}<div class="field full"><label>Assemblage possible avec ces éléments</label><div class="actions"><label class="checkbox"><input type="checkbox" name="assembly_kinds" value="barbell"> Barre</label><label class="checkbox"><input type="checkbox" name="assembly_kinds" value="dumbbell"> Haltères</label><label class="checkbox"><input type="checkbox" name="assembly_kinds" value="kettlebell"> Kettlebell</label></div></div><div class="full"><button class="button" type="submit">Ajouter</button></div></form></section>
    <section class="card"><h2>Résumé</h2><div class="metric">${formatNumber(data.summary.recorded_total_kg, 1)} / ${formatNumber(data.summary.declared_total_kit_kg, 1)} kg<small>Total configuré / kit déclaré</small></div><p class="${data.summary.exceeds_declared_total ? 'danger' : 'muted'}">${data.summary.exceeds_declared_total ? 'Le total configuré dépasse le kit déclaré.' : data.summary.configuration_complete ? 'Configuration exploitable pour les programmes.' : 'Configurez le matériel avant de générer un programme.'}</p><p class="small muted">${esc(data.summary.load_basis || '')}</p></section></div>
    <section class="card" style="margin-top:18px"><h2>Éléments</h2>${data.items.length ? `<div class="table-wrap"><table><thead><tr><th>Nom</th><th>Type</th><th>Poids unitaire</th><th>Quantité</th></tr></thead><tbody>${data.items.map(item => `<tr><td>${esc(item.name)}</td><td>${esc(item.kind)}${item.assembly_kinds?.length ? `<div class="row-sub">Assemblage : ${esc(item.assembly_kinds.join(', '))}</div>` : ''}</td><td>${formatNumber(item.unit_weight_kg)} kg</td><td>${item.quantity}</td></tr>`).join('')}</tbody></table></div>` : empty('Aucun élément configuré')}</section>`;
}

async function renderSources() {
  setActive('sources');
  const sources = await api('/sources');
  app.innerHTML = `${pageHead('Système', 'Sources et licences', 'URL, auteur, licence, date de consultation et statut de vérification.')}
    <section class="card"><div class="list">${sources.map(source => `<div class="row"><div class="row-main"><div class="row-title">${esc(source.name)}</div><div class="row-sub"><a href="${esc(source.url)}" target="_blank" rel="noopener noreferrer">${esc(source.url)}</a> · ${esc(source.license || 'Licence non renseignée')} · Consulté le ${formatDate(source.consulted_on)}</div><p class="small muted">${esc(source.notes || '')}</p></div>${badge(source.status)}</div>`).join('')}</div></section>
    <details class="card details"><summary>Ajouter une source</summary><form data-form="source" class="form-grid" style="margin-top:18px">${field('Type', 'kind', 'recipe', { required: true })}${field('Nom', 'name', '', { required: true })}${field('URL', 'url', '', { required: true })}${field('Licence', 'license')}${field('Auteur', 'author')}${field('Date de consultation', 'consulted_on', isoToday(), { type: 'date', required: true })}${selectField('Statut', 'status', 'unverified', Object.entries(statusLabels))}${textArea('Notes', 'notes')}<div class="full"><button class="button" type="submit">Enregistrer</button></div></form></details>`;
}

async function renderBackups() {
  setActive('backups');
  const [backups, meta] = await Promise.all([api('/backups'), api('/meta')]);
  app.innerHTML = `${pageHead('Système', 'Sauvegardes', 'Sauvegarde quotidienne locale, vérification SHA-256 et restauration contrôlée.', '<button class="button" data-action="create-backup">Sauvegarder maintenant</button>')}
    <div class="grid two"><section class="card"><h2>Planification</h2><form data-form="backup-settings" class="form-grid">${field('Horaire UTC', 'backup_time', meta.backup_time, { type: 'time', required: true })}${field('Versions conservées', 'backup_retention', meta.backup_retention, { type: 'number', min: 1, max: 365 })}<div class="full"><button class="button ghost" type="submit">Enregistrer</button></div></form><p class="small muted">Dernière restauration : ${esc(meta.last_restore || 'aucune')}</p></section>
    <section class="card"><h2>Versions</h2>${backups.length ? `<div class="list">${backups.map(backup => `<div class="row"><div class="row-main"><div class="row-title">${esc(backup.filename)}</div><div class="row-sub">${formatDate(backup.created_at)} · ${formatNumber(backup.size_bytes / 1024 / 1024, 2)} Mo</div></div><div class="actions"><button class="button ghost small" data-action="verify-backup" data-id="${esc(backup.filename)}">Vérifier</button><button class="button danger small" data-action="restore-backup" data-id="${esc(backup.filename)}">Restaurer</button></div></div>`).join('')}</div>` : empty('Aucune sauvegarde')}</section></div>`;
}

async function renderSettings() {
  setActive('settings');
  const [bootstrap, meta] = await Promise.all([api('/bootstrap'), api('/meta')]);
  const profile = bootstrap.profile;
  const nutrition = bootstrap.nutrition_settings;
  const sport = bootstrap.sport_settings;
  app.innerHTML = `${pageHead('Système', 'Paramètres', 'Profil commun et réglages propres à chaque module.')}
    <section class="card"><h2>Profil commun</h2><form data-form="profile" class="form-grid three">${field('Prénom', 'first_name', profile.first_name)}${field('Date de naissance (facultative si âge renseigné)', 'birth_date', profile.birth_date, { type: 'date' })}${field('Âge (années)', 'age_years', profile.age_years, { type: 'number', min: 0, max: 120 })}${selectField('Sexe', 'sex', profile.sex || 'other', [['other', 'Non précisé / autre'], ['female', 'Female'], ['male', 'Male']])}${field('Taille (cm)', 'height_cm', profile.height_cm, { type: 'number', step: '0.1' })}${field('Poids (facultatif)', 'weight_kg', profile.weight_kg, { type: 'number', step: '0.1' })}${textArea('Préférences générales', 'general_preferences', profile.general_preferences)}<div class="full"><button class="button" type="submit">Enregistrer le profil</button></div></form></section>
    <div class="grid two" style="margin-top:18px"><section class="card"><h2>Nutrition</h2><form data-form="nutrition-settings" class="form-grid">${field('Facteur d’activité', 'activity_factor', nutrition.activity_factor, { type: 'number', step: '0.05', min: 1, max: 2.5 })}${selectField('Objectif', 'goal', nutrition.goal || 'maintain', [['maintain', 'Maintenir'], ['lose', 'Perdre du poids'], ['gain', 'Prendre du muscle']])}${field('Ajustement calorique %', 'calorie_adjustment_pct', nutrition.calorie_adjustment_pct, { type: 'number', step: '0.1' })}${field('Calories manuelles', 'manual_calories', nutrition.manual_calories, { type: 'number' })}${field('% protéines', 'protein_pct', nutrition.protein_pct, { type: 'number', step: '0.1' })}${field('% glucides', 'carbs_pct', nutrition.carbs_pct, { type: 'number', step: '0.1' })}${field('% lipides', 'fat_pct', nutrition.fat_pct, { type: 'number', step: '0.1' })}${field('Budget min (€)', 'weekly_budget_min', nutrition.weekly_budget_min, { type: 'number', step: '0.1' })}${field('Budget max (€)', 'weekly_budget_max', nutrition.weekly_budget_max, { type: 'number', step: '0.1' })}${field('Code postal / zone tarifaire', 'postal_code', nutrition.postal_code)}<label class="checkbox full"><input type="checkbox" name="auto_deduct_stock" ${nutrition.auto_deduct_stock ? 'checked' : ''}> Déduire automatiquement les stocks à la validation des repas</label><div class="full"><button class="button" type="submit">Enregistrer la nutrition</button></div></form></section>
    <section class="card"><h2>Sport</h2><form data-form="sport-settings" class="form-grid">${selectField('Niveau', 'level', sport.level || 'beginner', [['beginner', 'Débutant'], ['intermediate', 'Intermédiaire'], ['advanced', 'Avancé']])}${selectField('Organisation', 'organization', sport.organization, [['full_body', 'Full Body'], ['upper_lower', 'Upper / Lower']])}${field('Séances / semaine', 'days_per_week', sport.days_per_week, { type: 'number', min: 3, max: 4 })}${field('Durée (min)', 'session_minutes', sport.session_minutes, { type: 'number', min: 20, max: 120 })}${field('Semaines', 'program_weeks', sport.program_weeks, { type: 'number', min: 4, max: 52 })}${field('Kit total (kg)', 'total_kit_kg', sport.total_kit_kg, { type: 'number', step: '0.5' })}${field('Incrément de progression (kg)', 'progression_increment_kg', sport.progression_increment_kg, { type: 'number', step: '0.5' })}<div class="full"><button class="button" type="submit">Enregistrer le sport</button></div></form></section></div>
    <section class="card" style="margin-top:18px"><h2>Accès réseau local</h2><form data-form="lan-settings" class="form-grid">${field('Nouveau code d’accès (facultatif)', 'pin', '', { type: 'password', min: 4 })}<label class="checkbox"><input type="checkbox" name="enabled" ${meta.lan_enabled ? 'checked' : ''}> Autoriser l’authentification sur le réseau local</label><div class="full"><button class="button ghost" type="submit">Enregistrer</button></div></form><p class="small muted">Le serveur reste sur 127.0.0.1 par défaut. Pour le téléphone, lancez-le sur votre Mac avec COMIDA_HOST=0.0.0.0 et ce code. Aucune exposition Internet n’est prévue.</p></section>`;
}

function renderLogin() {
  app.innerHTML = `${pageHead('Accès local', 'Code d’accès', 'Saisissez le code défini dans les paramètres du Mac.')}<form data-form="login" class="card" style="max-width:420px">${field('Code d’accès', 'pin', '', { type: 'password', required: true })}<button class="button" type="submit">Se connecter</button></form>`;
}

async function router() {
  const { parts, params } = parseHash();
  const [section, subsection, identifier, action] = parts;
  try {
    if (section === 'dashboard') return await renderDashboard();
    if (section === 'nutrition' && (!subsection || subsection === 'index')) return await renderNutrition();
    if (section === 'nutrition' && subsection === 'recipes' && identifier === 'new') return await renderRecipeForm();
    if (section === 'nutrition' && subsection === 'recipes' && identifier && (action === 'view' || params.get('view') === '1')) return await renderRecipeDetail(identifier);
    if (section === 'nutrition' && subsection === 'recipes' && identifier && (action === 'edit' || params.get('edit') === '1')) return await renderRecipeForm(identifier);
    if (section === 'nutrition' && subsection === 'recipes' && identifier) return await renderRecipeForm(identifier);
    if (section === 'nutrition' && subsection === 'recipes') return await renderRecipes();
    if (section === 'nutrition' && subsection === 'foods' && identifier) return await renderFoodForm(identifier);
    if (section === 'nutrition' && (subsection === 'stocks' || subsection === 'foods')) return await renderFoodsAndStocks();
    if (section === 'nutrition' && subsection === 'menu') return await renderMenu();
    if (section === 'nutrition' && subsection === 'shopping') return await renderShopping();
    if (section === 'nutrition' && subsection === 'batch') return await renderBatch();
    if (section === 'sport' && (!subsection || subsection === 'index')) return await renderSport();
    if (section === 'sport' && subsection === 'exercises' && identifier === 'new') return await renderExerciseForm();
    if (section === 'sport' && subsection === 'exercises' && identifier) return await renderExerciseForm(identifier);
    if (section === 'sport' && subsection === 'exercises') return await renderExercises();
    if (section === 'sport' && subsection === 'programs') return await renderPrograms(identifier || null);
    if (section === 'sport' && subsection === 'session') return await renderSession(identifier || null);
    if (section === 'sport' && subsection === 'history') return await renderHistory();
    if (section === 'sport' && subsection === 'metrics') return await renderMetrics();
    if (section === 'sport' && subsection === 'equipment') return await renderEquipment();
    if (section === 'sources') return await renderSources();
    if (section === 'backups') return await renderBackups();
    if (section === 'settings' || section === 'profile') return await renderSettings();
    return await renderDashboard();
  } catch (error) {
    if (error.auth) return;
    app.innerHTML = `${pageHead('Erreur', 'Impossible de charger cette page')}${empty(error.message)}<div class="actions"><button class="button ghost" data-action="retry">Réessayer</button></div>`;
  }
}

async function handleForm(form) {
  const type = form.dataset.form;
  const data = Object.fromEntries(new FormData(form).entries());
  const id = form.dataset.id;
  if (type === 'profile') {
    await api('/profile', { method: 'PUT', json: { ...data, age_years: num(data.age_years), height_cm: num(data.height_cm), weight_kg: num(data.weight_kg) } });
  } else if (type === 'nutrition-settings') {
    const json = { ...data, auto_deduct_stock: bool(form, 'auto_deduct_stock') };
    for (const key of ['activity_factor', 'calorie_adjustment_pct', 'manual_calories', 'protein_pct', 'carbs_pct', 'fat_pct', 'weekly_budget_min', 'weekly_budget_max']) json[key] = num(data[key]);
    await api('/nutrition/settings', { method: 'PUT', json });
  } else if (type === 'sport-settings') {
    const json = { ...data };
    for (const key of ['days_per_week', 'session_minutes', 'program_weeks', 'total_kit_kg', 'progression_increment_kg']) json[key] = num(data[key]);
    await api('/sport/settings', { method: 'PUT', json });
  } else if (type === 'food') {
    const json = { ...data, excluded: bool(form, 'excluded'), source_id: num(data.source_id) };
    for (const key of ['calories_kcal', 'protein_g', 'carbs_g', 'fat_g', 'nutrient_basis_qty']) json[key] = num(data[key]);
    for (const key of ['image_url', 'image_source_url', 'image_license', 'image_consulted_on', 'image_status']) json[key] = data[key] || null;
    await api(id ? `/foods/${id}` : '/foods', { method: id ? 'PUT' : 'POST', json });
  } else if (type === 'recipe') {
    const ingredients = [...form.querySelectorAll('.ingredient-row')].map(row => ({
      food_id: row.querySelector('.ing-food').value ? Number(row.querySelector('.ing-food').value) : null,
      name: row.querySelector('.ing-name').value,
      quantity: Number(row.querySelector('.ing-qty').value),
      unit: row.querySelector('.ing-unit').value,
      optional: row.querySelector('.ing-optional').checked,
    })).filter(item => item.name && item.quantity > 0);
    const json = { ...data, portions: Number(data.portions), prep_minutes: num(data.prep_minutes), favorite: bool(form, 'favorite'), ingredients };
    await api(id ? `/recipes/${id}` : '/recipes', { method: id ? 'PUT' : 'POST', json });
  } else if (type === 'lot') {
    await api('/stocks', { method: 'POST', json: { ...data, food_id: Number(data.food_id), quantity: Number(data.quantity), purchase_price: num(data.purchase_price) } });
  } else if (type === 'movement') {
    await api(`/stocks/${id}/movements`, { method: 'POST', json: { ...data, quantity_delta: Number(data.quantity_delta), recipe_id: num(data.recipe_id) } });
  } else if (type === 'menu-week') {
    await api('/menu/week', { method: 'PUT', json: data });
  } else if (type === 'slot') {
    await api(`/menu/slots?week_start=${form.dataset.week}`, { method: 'POST', json: { ...data, day_of_week: Number(data.day_of_week), enabled: bool(form, 'enabled') } });
  } else if (type === 'menu-item') {
    await api(`/menu/items/${id}`, { method: 'PUT', json: { recipe_id: Number(data.recipe_id), portions: Number(data.portions) } });
  } else if (type === 'mercadona-import') {
    const result = await api('/imports/mercadona/prices', { method: 'POST', body: new FormData(form) });
    notify(`${result.imported} prix importé(s), ${result.duplicates} doublon(s) ignoré(s)`);
    await router();
    return;
  } else if (type === 'price') {
    const json = { ...data, food_id: Number(data.food_id), format_qty: num(data.format_qty), package_price: Number(data.package_price), promo_price: num(data.promo_price), currency: data.currency || 'EUR', availability: data.availability || 'unknown' };
    for (const key of ['postal_code', 'valid_from', 'valid_to']) json[key] = data[key] || null;
    await api('/prices', { method: 'POST', json });
  } else if (type === 'batch') {
    const recipeIds = new FormData(form).getAll('recipe_ids').map(Number);
    await api('/batch-sessions', { method: 'POST', json: { ...data, recipe_ids: recipeIds, available_minutes: Number(data.available_minutes), portions: Number(data.portions) } });
  } else if (type === 'equipment') {
    const json = { ...data, unit_weight_kg: num(data.unit_weight_kg), quantity: Number(data.quantity), assembly_kinds: new FormData(form).getAll('assembly_kinds') };
    await api('/equipment', { method: 'POST', json });
  } else if (type === 'exercise') {
    const json = { ...data, source_id: num(data.source_id), rest_seconds: num(data.rest_seconds), primary_muscles: lines(data.primary_muscles), secondary_muscles: lines(data.secondary_muscles), instructions: lines(data.instructions), common_errors: lines(data.common_errors), easier_variants: lines(data.easier_variants), harder_variants: lines(data.harder_variants) };
    await api(id ? `/exercises/${id}` : '/exercises', { method: id ? 'PUT' : 'POST', json });
  } else if (type === 'media') {
    await api(`/exercises/${id}/media`, { method: 'POST', json: data });
  } else if (type === 'program') {
    await api('/programs', { method: 'POST', json: { ...data, weeks: Number(data.weeks), days_per_week: Number(data.days_per_week), session_minutes: Number(data.session_minutes) } });
  } else if (type === 'program-day') {
    await api(`/program-days/${id}`, { method: 'PUT', json: { ...data, day_of_week: Number(data.day_of_week), duration_minutes: Number(data.duration_minutes) } });
  } else if (type === 'workout-set') {
    const json = { ...data, program_exercise_id: num(data.program_exercise_id), exercise_id: Number(data.exercise_id), set_number: Number(data.set_number), prescribed_reps: num(data.prescribed_reps), actual_reps: Number(data.actual_reps), weight_kg: Number(data.weight_kg), rpe: num(data.rpe), quality: num(data.quality), rest_seconds: num(data.rest_seconds) };
    const created = await api(`/workouts/${id}/sets`, { method: 'POST', json });
    startRest(created.rest_seconds);
  } else if (type === 'metrics') {
    const json = { ...data };
    for (const key of ['weight_kg', 'waist_cm', 'chest_cm', 'hips_cm', 'arm_cm', 'thigh_cm']) json[key] = num(data[key]);
    await api('/metrics', { method: 'POST', json });
  } else if (type === 'photo') {
    const body = new FormData(form);
    await api(`/metrics/${data.metric_id}/photo`, { method: 'POST', body });
  } else if (type === 'source') {
    await api('/sources', { method: 'POST', json: data });
  } else if (type === 'backup-settings') {
    await api('/meta/backup', { method: 'PUT', json: { ...data, backup_retention: Number(data.backup_retention) } });
  } else if (type === 'lan-settings') {
    await api('/meta/lan', { method: 'PUT', json: { enabled: bool(form, 'enabled'), pin: data.pin || null } });
  } else if (type === 'login') {
    const result = await api('/auth/login', { method: 'POST', json: data });
    state.csrf = result.csrf_token;
    sessionStorage.setItem('comida_csrf', state.csrf);
  } else if (type === 'history-filter') {
    location.hash = `#/sport/history?exercise=${encodeURIComponent(data.exercise_id || '')}`;
    return;
  } else if (type === 'recipe-search') {
    const favorite = bool(form, 'favorite') ? '&favorite=1' : '';
    location.hash = `#/nutrition/recipes?q=${encodeURIComponent(data.q || '')}${favorite}`;
    return;
  } else if (type === 'exercise-search') {
    location.hash = `#/sport/exercises?q=${encodeURIComponent(data.q || '')}`;
    return;
  }
  notify('Enregistré');
  await router();
}

document.addEventListener('submit', event => {
  const form = event.target.closest('form[data-form]');
  if (!form) return;
  event.preventDefault();
  handleForm(form).catch(error => notify(error.message, true));
});

document.addEventListener('click', async event => {
  const button = event.target.closest('[data-action]');
  if (!button) return;
  const action = button.dataset.action;
  try {
    if (action === 'add-ingredient') {
      const list = document.getElementById('ingredient-list');
      const foods = [...list.querySelector('.ing-food').options].map(option => ({ id: option.value, name: option.textContent }));
      list.insertAdjacentHTML('beforeend', ingredientRow({}, foods.filter(food => food.id)));
    } else if (action === 'remove-ingredient') {
      button.closest('.ingredient-row').remove();
    } else if (action === 'generate-menu') {
      const mode = document.querySelector('form[data-form="menu-week"] select[name="mode"]').value;
      await api('/menu/generate', { method: 'POST', json: { week_start: button.dataset.week, mode } });
      notify('Menu généré');
      await router();
    } else if (action === 'validate-meal') {
      await api(`/menu/items/${button.dataset.id}/validate`, { method: 'POST' });
      notify('Repas validé et stocks déduits lorsque possible');
      await router();
    } else if (action === 'preset-slot') {
      const form = document.querySelector('form[data-form="slot"]');
      form.elements.slot_key.value = button.dataset.key;
      form.elements.label.value = button.dataset.label;
      form.elements.time.value = button.dataset.time;
    } else if (action === 'toggle-slot') {
      await api(`/menu/slots/${button.dataset.id}`, { method: 'PUT', json: { day_of_week: Number(button.dataset.day), slot_key: button.dataset.key, label: button.dataset.label, time: button.dataset.time || null, enabled: button.dataset.enabled === '1' } });
      notify(button.dataset.enabled === '1' ? 'Créneau activé' : 'Créneau désactivé');
      await router();
    } else if (action === 'delete-slot') {
      if (!confirm('Retirer ce créneau ?')) return;
      await api(`/menu/slots/${button.dataset.id}`, { method: 'DELETE' });
      notify('Créneau retiré');
      await router();
    } else if (action === 'delete-lot') {
      if (!confirm('Supprimer ce lot de quantité nulle ?')) return;
      await api(`/stocks/${button.dataset.id}`, { method: 'DELETE' });
      notify('Lot supprimé');
      await router();
    } else if (action === 'optimize-batch') {
      const form = document.querySelector('form[data-form="batch"]');
      const data = Object.fromEntries(new FormData(form).entries());
      const recipeIds = new FormData(form).getAll('recipe_ids').map(Number);
      const result = await api('/batch-sessions/optimize', { method: 'POST', json: { session_date: data.session_date, available_minutes: Number(data.available_minutes), recipe_ids: recipeIds } });
      notify(result.recipes.length ? `${result.recipes.length} recette(s), ${result.total_minutes} min, ${result.shared_ingredients} ingrédient(s) commun(s)` : 'Aucune combinaison dans le temps disponible');
    } else if (action === 'import-exercises') {
      const result = await api('/imports/exercises', { method: 'POST' });
      notify(`${result.imported} exercice(s) importé(s), aucune image importée`);
      await router();
    } else if (action === 'start-workout') {
      const workout = await api('/workouts', { method: 'POST', json: { program_day_id: Number(button.dataset.id) } });
      location.hash = `#/sport/session/${workout.id}`;
    } else if (action === 'workout-status') {
      await api(`/workouts/${button.dataset.id}/status`, { method: 'POST', json: { status: button.dataset.status } });
      await router();
    } else if (action === 'save-shopping-list') {
      const result = await api(`/shopping/lists?week_start=${encodeURIComponent(button.dataset.week)}`, { method: 'POST' });
      notify(`Panier enregistré : #${result.list_id}`);
      await router();
    } else if (action === 'create-backup') {
      await api('/backups', { method: 'POST' });
      notify('Sauvegarde vérifiée');
      await router();
    } else if (action === 'verify-backup') {
      await api(`/backups/${encodeURIComponent(button.dataset.id)}/verify`);
      notify('Sauvegarde intègre');
    } else if (action === 'restore-backup') {
      if (!confirm('Restaurer cette sauvegarde ? Les données actives seront remplacées après vérification.')) return;
      await api(`/backups/${encodeURIComponent(button.dataset.id)}/restore`, { method: 'POST' });
      notify('Sauvegarde restaurée');
      await router();
    } else if (action === 'stop-rest') {
      clearInterval(restInterval);
      document.getElementById('rest-timer').innerHTML = '';
    } else if (action === 'retry') {
      await router();
    }
  } catch (error) {
    notify(error.message, true);
  }
});

document.addEventListener('change', async event => {
  const input = event.target.closest('[data-product-select]');
  if (!input) return;
  try {
    await api(`/foods/${input.dataset.foodId}/preferred-price`, { method: 'PUT', json: { price_id: input.value ? Number(input.value) : null } });
    notify(input.value ? 'Produit manuel enregistré' : 'Sélection automatique réactivée');
    await router();
  } catch (error) {
    notify(error.message, true);
  }
});

document.addEventListener('change', async event => {
  const input = event.target.closest('[data-shopping-check]');
  if (!input) return;
  try {
    await api(`/shopping/check?week_start=${encodeURIComponent(input.dataset.week)}&food_id=${input.dataset.foodId}&checked=${input.checked}`, { method: 'POST' });
    notify(input.checked ? 'Produit coché' : 'Case décochée');
  } catch (error) {
    input.checked = !input.checked;
    notify(error.message, true);
  }
});

window.addEventListener('hashchange', router);
router();
