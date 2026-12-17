"use strict";

const view = document.querySelector("#view");
const esc = value => String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
const icon = id => `<svg aria-hidden="true"><use href="#${id}"/></svg>`;
const stages = {
  new: "Первичное обращение", clarifying: "Уточнение потребности",
  proposed: "Коммерческое предложение", negotiating: "Согласование условий",
  won: "Договор заключён", closed: "Закрыто без договора"
};
const badge = stage => `<span class="badge ${stage}"><span class="dot"></span>${stages[stage]}</span>`;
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
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw {code: "unexpected", message: "Сервер вернул неожиданный ответ. Повторите попытку."};
  }
  const result = await response.json();
  if (!response.ok) throw result;
  return result;
}

function money(value) {
  return rubles(value).replace(/\B(?=(\d{3})+,)/g, "\u00a0") + " ₽";
}

function metric(href, iconId, title, count) {
  return `<a class="metric panel" href="${href}">
    <span class="tile">${icon(iconId)}</span>
    <span>${title}<strong>${count}</strong></span>${icon("next")}</a>`;
}

function distribution(summary) {
  let offset = 0;
  const segments = [];
  const legend = Object.entries(stages).map(([stage, label]) => {
    const count = summary.stages[stage];
    if (count) {
      const start = offset;
      offset += 100 * count / summary.request_count;
      segments.push(`var(--${stage}) ${start}% ${offset}%`);
    }
    return `<a class="stage-link ${stage}" href="#/requests?stage=${stage}">
      <span class="dot"></span><span>${label}</span><strong>${count}</strong>${icon("next")}</a>`;
  }).join("");
  const fill = segments.length ? `conic-gradient(${segments.join(",")})` : "var(--line)";
  return `<section class="panel pad"><h2>Обращения по этапам</h2>
    <div class="distribution">
      <div class="ring" aria-hidden="true" style="background:${fill}">
        <div><strong>${summary.request_count}</strong>Всего</div>
      </div>
      <div class="legend">${legend}</div>
    </div></section>`;
}

function contractsPanel(rows) {
  const links = rows.map(d => `<a class="contract" href="#/requests/${d.request_id}?from=overview">
    <span class="contract-info"><strong>${esc(d.client_name)}</strong>
      <span>№ ${esc(d.number)} · ${dateLabel(d.signed_on)}</span></span>
    <strong>${money(d.amount_kopecks)}</strong>${icon("next")}</a>`).join("");
  return `<section class="panel pad"><h2>Заключённые договоры</h2>
    ${links || '<p>Здесь появятся договоры после их регистрации.</p>'}</section>`;
}

async function overview() {
  const summary = await api("overview");
  const action = summary.client_count ? add("#/requests/new", "Новое обращение")
    : add("#/clients/new", "Добавить клиента");
  return heading("Обзор", "Клиенты, обращения и договоры", action) +
    `<div class="metrics">
      ${metric("#/clients", "people", "Клиенты", summary.client_count)}
      ${metric("#/requests", "inbox", "Обращения", summary.request_count)}
      ${metric("#/requests?stage=won", "document", "Договоры", summary.contract_count)}
    </div>
    <div class="dashboard">${distribution(summary)}${contractsPanel(summary.contracts)}</div>`;
}

function requestList(rows, params = "") {
  return `<section class="panel">
    <div class="row head request"><span>Тема</span><span>Клиент</span><span>Дата</span><span>Этап</span></div>
    ${rows.map(r => `<a class="row request" href="#/requests/${r.id}${params}">
      <span class="name">${esc(r.subject)}</span><span>${esc(r.client_name)}</span>
      <span>${dateLabel(r.opened_on)}</span>${badge(r.stage)}${icon("next")}</a>`).join("")}</section>`;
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
  const title = heading("Обращения", "Поиск по клиенту и этапу работы", rows.length || query ? button : "");
  if (!rows.length && !query) return title + empty("Обращений пока нет",
    "Выберите клиента и опишите, какая помощь ему нужна.", button);
  return title + `<form class="filters">
    <label>${icon("search")}<input type="search" name="q" aria-label="Поиск по клиенту" placeholder="Поиск по клиенту"
    value="${esc(params.get("q") || "")}"></label>
    <select name="stage" aria-label="Этап"><option value="">Все этапы</option>
    ${Object.entries(stages).map(([stage, label]) =>
      `<option value="${stage}" ${params.get("stage") === stage ? "selected" : ""}>${label}</option>`).join("")}</select>
    <button>Найти</button>${query ? '<a class="btn" href="#/requests">Сбросить</a>' : ""}</form>` +
    (rows.length ? requestList(rows, esc(query)) : '<div class="panel pad">Ничего не найдено</div>');
}

const contactKinds = {call: "Звонок", email: "Письмо", meeting: "Встреча", closure: "Закрытие"};
const offerStates = {
  draft: "Черновик", pending: "Ожидает решения", accepted: "Принято",
  rejected: "Отклонено", withdrawn: "Отозвано"
};

function rubles(value) {
  const digits = value.padStart(3, "0");
  return digits.slice(0, -2) + "," + digits.slice(-2);
}

function kopecks(text, field) {
  const match = /^(\d+)(?:[,.](\d{1,2}))?$/.exec(text);
  if (!match) throw {field, message: "Введите неотрицательную сумму, например 1250,50"};
  const digits = (match[1] + (match[2] || "").padEnd(2, "0")).replace(/^0+(?=\d)/, "");
  if (digits.length > 19 || (digits.length === 19 && digits > "9223372036854775807")) {
    throw {field, message: "Сумма превышает допустимый предел"};
  }
  return digits;
}

function actionForm(r, action, title, fields, label) {
  const form = `<form class="editor" data-path="requests/${r.id}/${action}" data-action="${action}">
    ${fields}<div class="error" role="alert"></div><button class="primary">${label}</button></form>`;
  const expanded = action === "contract" || action === "offer" || (action === "interactions" && r.stage === "new");
  return title ? `<details ${expanded ? "open" : ""}><summary>${title}</summary>${form}</details>` : form;
}

function historyPanel(r) {
  const events = r.interactions.map(i => `<li><strong>${contactKinds[i.kind]}</strong>
    <time datetime="${i.occurred_on}">${dateLabel(i.occurred_on)}</time><p>${esc(i.comment)}</p></li>`).join("");
  const active = !["won", "closed"].includes(r.stage);
  const fields = input("occurred_on", "Дата контакта", today(), "date") +
    `<label>Вид контакта<select name="kind">
      <option value="call">Звонок</option><option value="email">Письмо</option>
      <option value="meeting">Встреча</option></select></label>
    <label>Комментарий<textarea name="comment" required></textarea></label>`;
  return `<section class="panel pad"><h2>История взаимодействий</h2>
    ${events ? `<ol class="history">${events}</ol>` : "<p>Запишите первый контакт для уточнения потребности.</p>"}
    ${active ? actionForm(r, "interactions", "Добавить контакт", fields, "Сохранить контакт") : ""}
    </section>`;
}

function offerPanel(r) {
  const o = r.offer;
  if (!o && r.stage !== "clarifying") return "";
  let body = "";
  if (!o) {
    body = actionForm(r, "offer", "Подготовить предложение",
      '<label>Описание решения<textarea required name="solution"></textarea></label>' +
      input("price_kopecks", "Стоимость, ₽") + input("terms", "Условия"), "Создать черновик");
  } else {
    body = `<dl><div><dt>Статус</dt><dd><span class="badge ${o.status}"><span class="dot"></span>${offerStates[o.status]}</span></dd></div>${detail("Стоимость", money(o.price_kopecks))}
      ${detail("Решение", o.solution)}${detail("Условия", o.terms)}
      ${o.decision_comment ? detail("Комментарий клиента", o.decision_comment) : ""}</dl>`;
    if (o.status === "draft") {
      body += actionForm(r, "submit", "", "<p>Отметьте передачу условий клиенту. Письмо не отправляется.</p>",
        "Передано на согласование");
    } else if (o.status === "pending") {
      body += actionForm(r, "decision", "", `<label>Решение клиента<select name="status" required>
        <option value="">Выберите решение</option><option value="accepted">Принято</option>
        <option value="rejected">Отклонено — закрыть без договора</option></select></label>
        <label>Комментарий клиента<textarea name="decision_comment" required></textarea></label>`,
        "Зафиксировать решение");
    }
  }
  return `<section class="panel pad"><h2>Коммерческое предложение</h2>${body}</section>`;
}

function outcomePanel(r) {
  if (r.contract) {
    const d = r.contract;
    return `<section class="panel pad"><h2>Договор № ${esc(d.number)}</h2>
      <dl>${detail("Дата заключения", dateLabel(d.signed_on))}${detail("Сумма", money(d.amount_kopecks))}</dl></section>`;
  }
  if (r.offer?.status === "accepted") {
    const fields = `<input type="hidden" name="client_id" value="${r.client_id}">
      <input type="hidden" name="offer_id" value="${r.offer.id}">` +
      input("number", "Номер договора") + input("signed_on", "Дата заключения", today(), "date") +
      input("amount_kopecks", "Сумма договора, ₽", rubles(r.offer.price_kopecks));
    return actionForm(r, "contract", "Зарегистрировать договор", fields, "Сохранить договор");
  }
  if (["new", "clarifying", "proposed"].includes(r.stage)) {
    return actionForm(r, "close", "Закрыть без договора",
      input("occurred_on", "Дата закрытия", today(), "date") +
      '<label>Причина закрытия<textarea name="comment" required></textarea></label>', "Закрыть обращение");
  }
  return "";
}

function requestCard(r, query) {
  const params = new URLSearchParams(query);
  let link = back("#/requests" + query, "Все обращения");
  if (params.get("client") === String(r.client_id)) link = back("#/clients/" + r.client_id, "К клиенту");
  if (params.get("from") === "overview") link = back("#/", "К обзору");
  return link + heading(r.subject, "Обращение № " + r.id, badge(r.stage)) +
    `<dl class="panel pad brief"><div><dt>Клиент</dt><dd><a href="#/clients/${r.client_id}">${esc(r.client.name)}</a></dd></div>
     ${detail("Дата обращения", dateLabel(r.opened_on))}
     <div class="full"><dt>Описание потребности</dt><dd>${esc(r.description)}</dd></div></dl>
     <div class="workflow"><div>${historyPanel(r)}</div><div>${offerPanel(r)}${outcomePanel(r)}</div></div>`;
}

function input(name, label, value = "", type = "text") {
  return `<label>${label}<input required type="${type}" name="${name}" value="${esc(value)}" ${name.endsWith("_kopecks") ? 'inputmode="decimal"' : ""}></label>`;
}

function editor(title, path, cancel, fields) {
  return '<div class="form-page">' + heading(title) + `<form class="panel pad editor" data-path="${path}">
    ${fields}<div class="error" role="alert"></div><div class="actions">
    <button class="primary">${path === "requests" ? "Зарегистрировать" : "Сохранить"}</button>
    <a class="btn" href="${cancel}">Отмена</a></div></form></div>`;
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
  // После ответа карточка строится заново. Не отправлять соседнюю форму параллельно.
  const buttons = view.querySelectorAll("form.editor button.primary");
  buttons.forEach(item => { item.disabled = true; });
  alert.textContent = "";
  form.querySelectorAll("[aria-invalid]").forEach(el => el.removeAttribute("aria-invalid"));
  try {
    for (const key in data) if (!data[key]) throw {field: key, message: "Заполните поле"};
    for (const field of ["client_id", "offer_id"]) {
      if (field in data) data[field] = Number(data[field]);
    }
    for (const field of ["price_kopecks", "amount_kopecks"]) {
      if (field in data) data[field] = kopecks(data[field], field);
    }
    if (form.dataset.action) {
      const updated = await api(path, "POST", form.dataset.action === "submit" ? undefined : data);
      if (form.isConnected) {
        const query = location.hash.match(/[?].*$/)?.[0] || "";
        const otherForms = [...view.querySelectorAll("form[data-action]")].filter(f => f !== form);
        view.innerHTML = requestCard(updated, query);
        // Не терять незавершённый ввод в соседних формах при добавлении контакта.
        for (const previous of otherForms) {
          const next = view.querySelector(`form[data-action="${previous.dataset.action}"]`);
          if (!next) continue;
          for (const field of previous.elements) {
            if (field.name && field.type !== "hidden") next.elements.namedItem(field.name).value = field.value;
          }
          if (previous.closest("details")) next.closest("details").open = previous.closest("details").open;
        }
      }
      return;
    }
    const saved = await api(path, path.includes("/") ? "PUT" : "POST", data);
    if (form.isConnected) location.hash = "/" + path.split("/")[0] + "/" + saved.id;
  } catch (error) {
    alert.textContent = error.code || error.field ? error.message : "Нет связи с сервером. Повторите попытку.";
    if (error.code === "conflict" && form.dataset.action) {
      const reload = document.createElement("button");
      reload.type = "button";
      reload.textContent = "Обновить карточку";
      reload.addEventListener("click", render);
      alert.append(reload);
    }
    const field = form.elements.namedItem(error.field);
    field?.setAttribute("aria-invalid", "true");
    field?.focus();
    if (!field) alert.scrollIntoView({block: "nearest"});
  } finally {
    buttons.forEach(item => { item.disabled = false; });
  }
});

async function render() {
  const hash = location.hash;
  const [route, raw] = hash.slice(2).split("?");
  const [section, id, action, extra] = route.split("/");
  const query = raw ? "?" + raw : "";
  const isClient = section === "clients";
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === "#/" + section) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  let html;
  try {
    if (extra !== undefined || (action && !(isClient && /^[1-9]\d*$/.test(id) && action === "edit"))) {
      throw {code: "not_found", message: "Страница не найдена"};
    }
    if (!section) html = await overview();
    else if (!isClient && section !== "requests") throw {code: "not_found", message: "Страница не найдена"};
    else if (!id) html = isClient ? await clients() : await requests(query);
    else if (id === "new") html = isClient ? clientForm() : await requestForm(query);
    else if (/^[1-9]\d*$/.test(id)) {
      if (isClient) {
        const c = await api("clients/" + id);
        html = action === "edit" ? clientForm(c) : clientCard(c);
      } else html = requestCard(await api("requests/" + id), query);
    } else throw {code: "not_found", message: "Страница не найдена"};
  } catch (error) {
    const parent = isClient ? "#/clients" : "#/requests";
    const link = section && (id || raw) ? back(parent, "К списку") : "";
    html = link + `<section class="panel pad" role="alert"><h2>Не удалось загрузить данные</h2>
      <p>${esc(error.code ? error.message : "Проверьте соединение с локальным сервером.")}</p>
      <button type="button" class="retry">Повторить</button></section>`;
  }
  if (hash !== location.hash) return;
  view.innerHTML = html;
  view.querySelector(".retry")?.addEventListener("click", render);
  document.title = (view.querySelector("h1, h2")?.textContent || "Реестр") + " · IT Client Hub";
  window.scrollTo(0, 0);
}

window.addEventListener("hashchange", render);
render();
