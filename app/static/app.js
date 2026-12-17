"use strict";

const view = document.querySelector("#view");
const esc = value => String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
const icon = id => `<svg aria-hidden="true"><use href="#${id}"/></svg>`;
const badge = '<span class="badge">Первичное обращение</span>';
const back = (href, text) => `<a class="back" href="${esc(href)}">${icon("back")}${text}</a>`;
const add = (href, text) => `<a class="btn primary" href="${href}">${icon("plus")}${text}</a>`;
const heading = (title, hint = "", action = "") => `
  <div class="heading"><div><h1>${esc(title)}</h1>${hint ? `<p>${hint}</p>` : ""}</div>${action}</div>`;
const empty = (title, hint, action) => `
  <div class="panel empty"><img src="/empty.svg" alt=""><h2>${title}</h2><p>${hint}</p>${action}</div>`;
const detail = (label, text) => `<div><dt>${label}</dt><dd>${esc(text)}</dd></div>`;
const dateLabel = iso => iso.split("-").reverse().join(".");
const today = () => {
  const now = new Date();
  return new Date(now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};

async function api(path, method = "GET", data) {
  const response = await fetch("/api/" + path, {
    method, headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) throw result;
  return result;
}

function requestList(rows, params = "") {
  return `<section class="panel">
    <div class="row head request"><span>Тема</span><span>Клиент</span><span>Дата</span><span>Этап</span></div>
    ${rows.map(r => `<a class="row request" href="#/requests/${r.id}${params}">
      <span class="name">${esc(r.subject)}</span><span>${esc(r.client_name)}</span>
      <span>${dateLabel(r.opened_on)}</span>${badge}${icon("next")}</a>`).join("")}</section>`;
}

async function clients() {
  const rows = await api("clients");
  const button = add("#/clients/new", "Добавить клиента");
  const title = heading("Клиенты", "Карточки клиентов и контактные данные", rows.length ? button : "");
  if (!rows.length) return title + empty("Добавьте первого клиента",
    "Сохраните контактные данные, чтобы регистрировать обращения клиента.", button);
  return title + `<section class="panel">
    <div class="row head"><span>Название</span><span>Контактное лицо</span><span>Контактные данные</span></div>
    ${rows.map(c => `<a class="row" href="#/clients/${c.id}">
      <span class="name"><span class="avatar" aria-hidden="true">${esc(c.name[0].toUpperCase())}</span>${esc(c.name)}</span>
      <span>${esc(c.contact_person)}</span><span>${esc(c.contact_details)}</span>${icon("next")}</a>`).join("")}
    </section>`;
}

function clientCard(c) {
  const rows = c.requests.map(r => ({...r, client_name: c.name}));
  return back("#/clients", "Все клиенты") +
    heading(c.name, "", `<a class="btn" href="#/clients/${c.id}/edit">Изменить</a>`) +
    `<dl class="panel pad">${detail("Контактное лицо", c.contact_person)}
    ${detail("Контактные данные", c.contact_details)}</dl>
    <div class="heading"><h2>Обращения клиента</h2>${add("#/requests/new?client=" + c.id, "Новое обращение")}</div>
    ${rows.length ? requestList(rows, "?client=" + c.id) : '<div class="panel pad">У клиента пока нет обращений.</div>'}`;
}

async function requests(query) {
  const rows = await api("requests" + query);
  const button = add("#/requests/new", "Новое обращение");
  const params = new URLSearchParams(query);
  const title = heading("Обращения", "Зарегистрированные потребности клиентов", rows.length || query ? button : "");
  if (!rows.length && !query) return title + empty("Обращений пока нет",
    "Выберите клиента и опишите, какая помощь ему нужна.", button);
  return title + `<form class="filters">
    <label>${icon("search")}<input type="search" name="q" aria-label="Поиск по клиенту" placeholder="Поиск по клиенту"
    value="${esc(params.get("q") || "")}"></label>
    <select name="stage" aria-label="Этап"><option value="">Все этапы</option>
    <option value="new" ${params.has("stage") ? "selected" : ""}>Первичное обращение</option></select>
    <button>Найти</button>${query ? '<a class="btn" href="#/requests">Сбросить</a>' : ""}</form>` +
    (rows.length ? requestList(rows, esc(query)) : '<div class="panel pad">Ничего не найдено</div>');
}

function requestCard(r, query) {
  const from = new URLSearchParams(query).get("client") === String(r.client_id);
  return back(from ? "#/clients/" + r.client_id : "#/requests" + query,
    from ? "К клиенту" : "Все обращения") + heading(r.subject, "Обращение № " + r.id, badge) +
    `<dl class="panel pad"><div><dt>Клиент</dt><dd><a href="#/clients/${r.client_id}">${esc(r.client.name)}</a></dd></div>
     ${detail("Дата обращения", dateLabel(r.opened_on))}
     <div class="full"><dt>Описание потребности</dt><dd>${esc(r.description)}</dd></div></dl>`;
}

function input(name, label, value = "", type = "text") {
  return `<label>${label}<input required type="${type}" name="${name}" value="${esc(value)}"></label>`;
}

function editor(title, path, cancel, fields) {
  return heading(title) + `<form class="panel pad editor" data-path="${path}">
    ${fields}<div class="error" role="alert"></div><div class="actions">
    <button class="primary">${path === "requests" ? "Зарегистрировать" : "Сохранить"}</button>
    <a class="btn" href="${cancel}">Отмена</a></div></form>`;
}

function clientForm(c = {}) {
  const path = c.id ? "clients/" + c.id : "clients";
  return editor(c.id ? "Изменить клиента" : "Новый клиент", path, "#/" + path,
    input("name", "Название клиента", c.name) + input("contact_person", "Контактное лицо", c.contact_person)
    + input("contact_details", "Контактные данные", c.contact_details));
}

async function requestForm(query) {
  const rows = await api("clients");
  if (!rows.length) return empty("Сначала добавьте клиента",
    "Каждое обращение должно быть связано с клиентом.", add("#/clients/new", "Добавить клиента"));
  const client = rows.find(c => String(c.id) === new URLSearchParams(query).get("client"));
  return editor("Новое обращение", "requests", client ? "#/clients/" + client.id : "#/requests",
    `<label>Клиент<select name="client_id" required><option value="">Выберите клиента</option>
    ${rows.map(c => `<option value="${c.id}" ${c === client ? "selected" : ""}>${esc(c.name)} · № ${c.id}</option>`).join("")}
    </select></label>` + input("subject", "Тема") +
    '<label>Описание потребности<textarea required name="description"></textarea></label>' +
    input("opened_on", "Дата обращения", today(), "date"));
}

view.addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.target;
  const data = Object.fromEntries(new FormData(form));
  for (const key in data) data[key] = data[key].trim();
  const path = form.dataset.path;
  if (!path) {
    const params = new URLSearchParams();
    for (const key in data) if (data[key]) params.set(key, data[key]);
    location.hash = "/requests" + (params.size ? "?" + params : "");
    return;
  }
  const alert = form.querySelector(".error");
  const button = form.querySelector("button");
  if (button.disabled) return;
  button.disabled = true;
  alert.textContent = "";
  form.querySelectorAll("[aria-invalid]").forEach(el => el.removeAttribute("aria-invalid"));
  try {
    for (const key in data) if (!data[key]) throw {field: key, message: "Заполните поле"};
    if (path === "requests") data.client_id = Number(data.client_id);
    const saved = await api(path, path.includes("/") ? "PUT" : "POST", data);
    if (form.isConnected) location.hash = "/" + path.split("/")[0] + "/" + saved.id;
  } catch (error) {
    alert.textContent = error.code || error.field ? error.message : "Нет связи с сервером. Повторите попытку.";
    const field = form.elements.namedItem(error.field);
    field?.setAttribute("aria-invalid", "true");
    field?.focus();
  } finally {
    button.disabled = false;
  }
});

async function render() {
  const hash = location.hash;
  const [route, raw] = hash.slice(2).split("?");
  const [section, id, action] = route.split("/");
  const query = raw ? "?" + raw : "";
  const isClient = section !== "requests";
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === (isClient ? "#/clients" : "#/requests")) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  let html;
  try {
    if (!id) html = isClient ? await clients() : await requests(query);
    else if (id === "new") html = isClient ? clientForm() : await requestForm(query);
    else if (/^[1-9]\d*$/.test(id)) {
      if (isClient) {
        const c = await api("clients/" + id);
        html = action === "edit" ? clientForm(c) : clientCard(c);
      } else html = requestCard(await api("requests/" + id), query);
    } else throw {code: "not_found", message: "Страница не найдена"};
  } catch (error) {
    html = back(isClient ? "#/clients" : "#/requests", "К списку") +
      `<div class="panel pad" role="alert">${esc(error.code ? error.message : "Не удалось загрузить данные. Обновите страницу.")}</div>`;
  }
  if (hash !== location.hash) return;
  view.innerHTML = html;
  document.title = (view.querySelector("h1, h2")?.textContent || "Реестр") + " · IT Client Hub";
  window.scrollTo(0, 0);
}

window.addEventListener("hashchange", render);
render();
