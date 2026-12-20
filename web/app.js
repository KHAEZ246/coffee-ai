const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const icon = (name, className = "") => {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  if (className) svg.setAttribute("class", className);
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#i-${name}`);
  svg.append(use);
  return svg;
};

function setView(name) {
  $$(".view").forEach((view) => view.classList.toggle("is-visible", view.id === `view-${name}`));
  $$(".nav-item").forEach((button) => button.classList.toggle("is-active", button.dataset.view === name));
  $("#page-breadcrumb").textContent = name === "chat" ? "Asisten" : "Pustaka kopi";
  if (name === "library") refreshSources();
}

async function request(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "Permintaan belum berhasil.");
  return payload;
}

function safeHttpUrl(rawUrl) {
  if (!rawUrl) return "";
  try {
    const parsed = new URL(rawUrl, window.location.origin);
    return ["http:", "https:"].includes(parsed.protocol) ? parsed.href : "";
  } catch {
    return "";
  }
}

let activeConversationId = null;

function clearMessages() {
  $("#message-list").replaceChildren();
  $("#chat-intro").classList.remove("hidden");
}

function appendInlineMarkdown(container, text, sources, key) {
  const tokenPattern = /(\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`\n]+`|\[(\d+(?:\s*,\s*\d+)*)\])/g;
  let cursor = 0;
  for (const match of text.matchAll(tokenPattern)) {
    container.append(document.createTextNode(text.slice(cursor, match.index)));
    if (match[0].startsWith("[")) {
      match[2].split(",").map((id) => id.trim()).forEach((id, index) => {
        if (index) container.append(document.createTextNode(", "));
        const source = sources.find((item) => String(item.citation_id) === id);
        if (!source) { container.append(document.createTextNode(`[${id}]`)); return; }
        const wrap = document.createElement("span"); wrap.className = "inline-citation-wrap";
        const link = document.createElement("a"); link.className = "inline-citation"; link.href = `#ref-${key}-${id}`; link.textContent = `[${id}]`;
        link.setAttribute("aria-label", `Rujukan ${id}: ${source.reference_title || source.title}`);
        const preview = document.createElement("span"); preview.className = "citation-tooltip";
        const title = document.createElement("b"); title.textContent = source.reference_title || source.title || "Referensi kopi";
        const detail = document.createElement("small"); detail.textContent = [source.author, source.year, source.page_label].filter(Boolean).join(" · ");
        const excerpt = document.createElement("span"); excerpt.textContent = source.excerpt || "Buka sumber untuk melihat rujukan lengkap.";
        preview.append(title, detail, excerpt); wrap.append(link, preview); container.append(wrap);
      });
    } else {
      const strong = match[0].startsWith("**"), code = match[0].startsWith("`");
      const node = document.createElement(code ? "code" : strong ? "strong" : "em");
      node.textContent = match[0].slice(strong ? 2 : 1, strong ? -2 : -1); container.append(node);
    }
    cursor = match.index + match[0].length;
  }
  container.append(document.createTextNode(text.slice(cursor)));
}

function buildCitedText(container, text, sources, key) {
  const lines = text.replace(/\r/g, "").split("\n");
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    if (/^\|.*\|\s*$/.test(line) && i + 1 < lines.length && /^\|?\s*:?-{3,}/.test(lines[i + 1])) {
      const rows = [line];
      i += 2;
      while (i < lines.length && /^\|.*\|\s*$/.test(lines[i])) rows.push(lines[i++]);
      const table = document.createElement("table"), head = document.createElement("thead"), body = document.createElement("tbody");
      const cells = (row) => row.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());
      const hr = document.createElement("tr"); cells(rows[0]).forEach((value) => { const th = document.createElement("th"); appendInlineMarkdown(th, value, sources, key); hr.append(th); }); head.append(hr);
      rows.slice(1).forEach((row) => { const tr = document.createElement("tr"); cells(row).forEach((value) => { const td = document.createElement("td"); appendInlineMarkdown(td, value, sources, key); tr.append(td); }); body.append(tr); });
      table.append(head, body); container.append(table); continue;
    }
    const heading = line.match(/^(#{1,3})\s+(.+)/);
    if (heading) { const h = document.createElement(`h${heading[1].length + 2}`); appendInlineMarkdown(h, heading[2], sources, key); container.append(h); i++; continue; }
    const listMatch = line.match(/^\s*([-*]|\d+\.)\s+(.+)/);
    if (listMatch) {
      const ordered = listMatch[1].endsWith("."), list = document.createElement(ordered ? "ol" : "ul");
      while (i < lines.length) { const item = lines[i].match(/^\s*([-*]|\d+\.)\s+(.+)/); if (!item || item[1].endsWith(".") !== ordered) break; const li = document.createElement("li"); appendInlineMarkdown(li, item[2], sources, key); list.append(li); i++; }
      container.append(list); continue;
    }
    const paragraph = document.createElement("p"); appendInlineMarkdown(paragraph, line, sources, key); container.append(paragraph); i++;
  }
}

let messageSequence = 0;
function addMessage(role, text, sources = []) {
  const key = `m${++messageSequence}`;
  const row = document.createElement("article");
  row.className = `message ${role}`;
  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  if (role === "assistant") avatar.append(icon("cup"));
  else avatar.textContent = "You";
  const body = document.createElement("div");
  body.className = "message-content";
  const name = document.createElement("div");
  name.className = "message-role";
  name.textContent = role === "assistant" ? "coffe.ai" : "You";
  const content = document.createElement("div");
  content.className = "message-text";
  if (role === "assistant") buildCitedText(content, text, sources, key);
  else content.textContent = text;
  body.append(name, content);
  if (role === "assistant" && sources.length) {
    const sourceArea = document.createElement("div");
    sourceArea.className = "message-sources";
    const label = document.createElement("div");
    label.className = "source-label";
    label.textContent = "RUJUKAN";
    sourceArea.append(label);
    sources.forEach((source) => {
      const href = safeHttpUrl(source.url);
      const card = document.createElement(href ? "a" : "div");
      card.className = "citation-card";
      card.id = `ref-${key}-${source.citation_id}`;
      if (href) {
        card.href = href;
        card.target = "_blank";
        card.rel = "noopener noreferrer";
      }
      const number = document.createElement("span");
      number.className = "citation-num";
      number.textContent = `[${(source.citation_ids || [source.citation_id]).join(", ")}]`;
      const copy = document.createElement("span");
      copy.className = "citation-copy";
      const title = document.createElement("b");
      title.textContent = source.reference_title || source.title || "Referensi kopi";
      const details = document.createElement("small");
      details.textContent = [source.author, source.year, source.page_label].filter(Boolean).join(" · ");
      copy.append(title, details);
      card.append(number, copy);
      if (href) card.append(icon("arrow", "citation-arrow"));
      sourceArea.append(card);
    });
    body.append(sourceArea);
  }
  row.append(avatar, body);
  $("#message-list").append(row);
  const list = $("#message-list");
  list.scrollTop = list.scrollHeight;
  return row;
}
function showThinking() {
  const row = document.createElement("article");
  row.className = "message assistant thinking-row";
  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  avatar.append(icon("cup"));
  const copy = document.createElement("div");
  copy.className = "thinking";
  copy.append(document.createTextNode("Searching your sources"));
  const dots = document.createElement("span");
  dots.className = "dots";
  for (let i = 0; i < 3; i += 1) dots.append(document.createElement("i"));
  copy.append(dots);
  row.append(avatar, copy);
  $("#message-list").append(row);
  const list = $("#message-list");
  list.scrollTop = list.scrollHeight;
  return row;
}

async function sendMessage(message) {
  const clean = message.trim();
  if (!clean) return;
  $("#chat-intro").classList.add("hidden");
  addMessage("user", clean);
  const thinking = showThinking();
  $("#chat-input").value = "";
  $("#chat-input").style.height = "auto";
  try {
    if (!activeConversationId) await createNewConversation();
    const result = await request(`/api/conversations/${activeConversationId}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: clean }),
    });
    thinking.remove();
    addMessage("assistant", result.answer || "Belum ada jawaban.", result.sources || []);
    await refreshConversations();
  } catch (error) {
    thinking.remove();
    addMessage("assistant", error.message);
  }
}

async function createNewConversation() {
  const result = await request("/api/conversations", { method: "POST" });
  activeConversationId = result.id;
  clearMessages();
  await refreshConversations();
}

async function openConversation(id) {
  const result = await request(`/api/conversations/${id}`);
  activeConversationId = result.id;
  clearMessages();
  if (result.messages.length) $("#chat-intro").classList.add("hidden");
  result.messages.forEach((message) => addMessage(message.role, message.content, message.sources || []));
  await refreshConversations();
}

async function refreshConversations() {
  const container = $("#conversation-list");
  if (!container) return;
  try {
    const result = await request("/api/conversations");
    container.replaceChildren();
    (result.conversations || []).forEach((item) => {
      const row = document.createElement("div");
      row.className = `conversation-row${item.id === activeConversationId ? " active" : ""}${item.pinned ? " pinned" : ""}`;
      const open = document.createElement("button");
      open.className = "conversation-item";
      open.type = "button";
      open.textContent = item.title || "Chat baru";
      open.title = item.title || "Chat baru";
      open.addEventListener("click", () => openConversation(item.id));
      row.append(open);
      const actions = document.createElement("div");
      actions.className = "conversation-actions";
      const pin = document.createElement("button");
      pin.type = "button";
      pin.className = "conversation-action";
      pin.title = item.pinned ? "Lepas pin" : "Pin chat";
      pin.setAttribute("aria-label", pin.title);
      pin.append(icon("pin"));
      pin.addEventListener("click", async (event) => {
        event.stopPropagation();
        await request(`/api/conversations/${item.id}/pin`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pinned: !item.pinned }) });
        await refreshConversations();
      });
      const rename = document.createElement("button");
      rename.type = "button";
      rename.className = "conversation-action";
      rename.title = "Ubah judul";
      rename.setAttribute("aria-label", "Ubah judul");
      rename.append(icon("edit"));
      rename.addEventListener("click", async (event) => {
        event.stopPropagation();
        const title = window.prompt("Judul chat", item.title || "");
        if (title === null || !title.trim()) return;
        await request(`/api/conversations/${item.id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title: title.trim() }) });
        await refreshConversations();
      });
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "conversation-action delete-action";
      remove.title = "Hapus chat";
      remove.setAttribute("aria-label", "Hapus chat");
      remove.append(icon("trash"));
      remove.addEventListener("click", async (event) => {
        event.stopPropagation();
        if (!window.confirm(`Hapus chat “${item.title}” beserta pesannya?`)) return;
        await request(`/api/conversations/${item.id}`, { method: "DELETE" });
        if (activeConversationId === item.id) {
          activeConversationId = null;
          clearMessages();
        }
        await refreshConversations();
        if (!activeConversationId) {
          const remaining = (await request("/api/conversations")).conversations;
          if (remaining.length) await openConversation(remaining[0].id);
          else await createNewConversation();
        }
      });
      actions.append(pin, rename, remove);
      row.append(actions);
      container.append(row);
    });
  } catch (error) { console.error("Riwayat chat tidak bisa dimuat", error); }
}
function renderSource(source) {
  const row = document.createElement("tr");
  const documentCell = document.createElement("td");
  const documentWrap = document.createElement("div");
  documentWrap.className = "doc-cell";
  const fileIcon = document.createElement("span");
  fileIcon.className = "doc-icon";
  fileIcon.append(icon("file"));
  const titleWrap = document.createElement("span");
  const title = document.createElement("b");
  title.textContent = source.title || source.filename;
  const subtitle = document.createElement("small");
  subtitle.textContent = [source.reference_title, source.author, source.publisher].filter(Boolean).join(" · ") || source.filename;
  titleWrap.append(title, subtitle);
  documentWrap.append(fileIcon, titleWrap);
  documentCell.append(documentWrap);
  const topicCell = document.createElement("td");
  const topic = document.createElement("span");
  topic.className = "topic-tag";
  topic.textContent = source.topic || source.kind || "Coffee";
  topicCell.append(topic);
  const yearCell = document.createElement("td");
  yearCell.textContent = source.year || "—";
  const contentCell = document.createElement("td");
  contentCell.className = "count-cell";
  contentCell.textContent = source.pages ? `${source.chunks} chunks · ${source.pages} pages` : `${source.chunks} chunks`;
  const linkCell = document.createElement("td");
  const href = safeHttpUrl(source.url);
  if (href) {
    const link = document.createElement("a");
    link.className = "source-open";
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.setAttribute("aria-label", "Open source reference");
    link.append(icon("arrow"));
    linkCell.append(link);
  }
  row.append(documentCell, topicCell, yearCell, contentCell, linkCell);
  return row;
}

let sourceCache = [];
let sourcePage = 1;
const SOURCES_PER_PAGE = 10;
function renderSources() {
  const body = $("#source-rows");
  const filter = $("#source-search").value.trim().toLowerCase();
  const filtered = sourceCache.filter((source) => [source.title, source.author, source.topic, source.publisher, source.year].join(" ").toLowerCase().includes(filter));
  body.replaceChildren();
  const pageCount = Math.max(1, Math.ceil(filtered.length / SOURCES_PER_PAGE));
  sourcePage = Math.min(sourcePage, pageCount);
  $("#source-pagination").replaceChildren();
  if (!filtered.length) {
    const empty = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "empty-cell";
    cell.textContent = filter ? "Tidak ada sumber yang cocok dengan pencarian." : "Belum ada sumber yang diindeks.";
    empty.append(cell);
    body.append(empty);
    return;
  }
  filtered.slice((sourcePage - 1) * SOURCES_PER_PAGE, sourcePage * SOURCES_PER_PAGE).forEach((source) => body.append(renderSource(source)));
  const pagination = $("#source-pagination"); pagination.replaceChildren();
  if (filtered.length > SOURCES_PER_PAGE) {
    const makeButton = (label, page, disabled = false) => { const button = document.createElement("button"); button.type = "button"; button.textContent = label; button.disabled = disabled; button.className = `page-button${page === sourcePage ? " current" : ""}`; button.addEventListener("click", () => { sourcePage = page; renderSources(); }); return button; };
    pagination.append(makeButton("‹", sourcePage - 1, sourcePage === 1));
    for (let page = 1; page <= pageCount; page++) pagination.append(makeButton(String(page), page));
    pagination.append(makeButton("›", sourcePage + 1, sourcePage === pageCount));
    const count = document.createElement("span"); count.className = "page-count"; count.textContent = `${filtered.length} dokumen`; pagination.append(count);
  }
}

async function refreshSources() {
  try {
    const result = await request("/api/admin/sources");
    sourceCache = result.sources || [];
    sourcePage = 1;
    renderSources();
    $("#lib-source-count").textContent = sourceCache.length;
    $("#lib-chunk-count").textContent = result.chunks || 0;
    $("#lib-topic-count").textContent = new Set(sourceCache.map((source) => source.topic).filter(Boolean)).size;
  } catch (error) {
    $("#source-rows").replaceChildren();
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "empty-cell";
    cell.textContent = error.message;
    row.append(cell);
    $("#source-rows").append(row);
  }
}

async function refreshHealth() {
  const dot = $(".top-status .status-dot");
  try {
    const health = await request("/health");
    dot.classList.add("online");
    $("#sidebar-status").textContent = health.model_ready ? "Asisten siap" : "Tambahkan Groq key di .env";
    $("#top-status-text").textContent = health.model_ready ? "Asisten siap" : "Perlu API key";
  } catch {
    dot.classList.add("offline");
    $("#sidebar-status").textContent = "Layanan tidak tersedia";
    $("#top-status-text").textContent = "Layanan tidak tersedia";
  }
}

$$(".nav-item, [data-view='library'], #open-library").forEach((button) => {
  button.addEventListener("click", () => setView(button.dataset.view || "library"));
});
$$(".suggestion, .topic-link").forEach((button) => button.addEventListener("click", () => sendMessage(button.dataset.prompt)));

$("#chat-form").addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage($("#chat-input").value);
});
$("#chat-input").addEventListener("input", (event) => {
  const input = event.currentTarget;
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 160)}px`;
});
$("#chat-input").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    $("#chat-form").requestSubmit();
  }
});
$("#source-search").addEventListener("input", () => { sourcePage = 1; renderSources(); });
$("#scroll-to-upload").addEventListener("click", () => $("#upload-card").scrollIntoView({ behavior: "smooth" }));

const fileInput = $("#source-file");
fileInput.addEventListener("change", () => {
  $("#file-name").textContent = fileInput.files[0]?.name || "Pilih file atau seret ke sini";
});
const dropzone = $(".file-drop");
dropzone.addEventListener("dragover", (event) => { event.preventDefault(); dropzone.classList.add("dragging"); });
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragging"));
dropzone.addEventListener("drop", (event) => {
  event.preventDefault();
  dropzone.classList.remove("dragging");
  if (event.dataTransfer.files.length) {
    fileInput.files = event.dataTransfer.files;
    fileInput.dispatchEvent(new Event("change", { bubbles: true }));
  }
});

$("#upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = $("#upload-message");
  const button = $("#upload-form button[type='submit']");
  if (!fileInput.files.length) return;
  button.disabled = true;
  button.textContent = "Indexing…";
  message.className = "upload-message";
  message.textContent = "Membaca halaman dan menyiapkan metadata sumber…";
  try {
    const result = await request("/api/admin/upload", { method: "POST", body: new FormData(event.currentTarget) });
    message.classList.add("success");
    message.textContent = `${result.message} ${result.chunks} potongan teks diindeks.`;
    event.currentTarget.reset();
    $("#file-name").textContent = "Pilih file atau seret ke sini";
    await refreshSources();
  } catch (error) {
    message.classList.add("error");
    message.textContent = error.message;
  } finally {
    button.disabled = false;
    button.innerHTML = "<svg><use href='#i-upload'></use></svg> Unggah &amp; indeks";
  }
});

refreshHealth();
refreshSources();
$("#new-chat").addEventListener("click", createNewConversation);
refreshConversations().then(async () => {
  const response = await request("/api/conversations");
  if (response.conversations?.length) await openConversation(response.conversations[0].id);
  else await createNewConversation();
}).catch((error) => console.error(error));
