"use strict";

const $ = selector => document.querySelector(selector);
const make = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
};
function icon(id) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS(svg.namespaceURI, "use");
  use.setAttribute("href", "#" + id);
  svg.setAttribute("aria-hidden", "true");
  svg.append(use);
  return svg;
}
const modal = $("dialog");
const field = $("#question");
const feed = $("#feed");
const tabs = [];
const files = new Map([["library", "UAE Labour Law"]]);
const mobile = matchMedia("(max-width:820px)");
let current;
let busy = false;
let health;
let notes = [];

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(path, {signal: AbortSignal.timeout(210000), ...options});
  } catch {
    throw new Error("Couldn’t connect to LexAEON. Please try again.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new Error(data?.detail || "Request failed. Please try again.");
  return data;
}

function show(title) {
  $("#heading").textContent = title;
  $("#body").replaceChildren();
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
  return $("#body");
}
function setSidebar(open) {
  document.body.classList.toggle("open", mobile.matches && open);
  document.body.classList.toggle("closed", !mobile.matches && !open);
  $("#toggle").setAttribute("aria-expanded", String(open));
  $("main").inert = mobile.matches && open;
  if (mobile.matches && open) $("#new").focus();
}
function hideDrawer() {
  if (mobile.matches) setSidebar(false);
}
mobile.onchange = () => setSidebar(!mobile.matches);
$("#toggle").onclick = () => setSidebar($("#toggle").getAttribute("aria-expanded") !== "true");
$("#scrim").onclick = hideDrawer;
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && !modal.open) hideDrawer();
});
$("#close").onclick = () => modal.close();
modal.onclick = e => { if (e.target === modal) modal.close(); };
$("#about").onclick = $("#disclaimer").onclick = () => {
  hideDrawer();
  const body = show("About LexAEON");
  body.append(
    make("p", "LexAEON is a UAE labour law research demo. It provides general legal information only. It cannot give legal advice or decide how a rule applies to your case."),
    make("p", "The library contains English summaries of selected provisions of Federal Decree-Law No. 33 of 2021. They may be incomplete or outdated. Check the current official Arabic text and consult a qualified UAE lawyer before acting."),
    make("p", "Ask a complete question each time. Only your selected source is searched. Chats stay in this page until you reload it."),
    make("p", health?.uploads ? "Use public, non-sensitive PDFs only. Extracted text is held temporarily on this server. Uploaded material is not verified." : "PDF uploads are disabled in this demo."),
    make("p", health?.retrieval === "compact" ? "MiniLM + FAISS · FLAN-T5 Small generates a highlighted phrase. Only exact source matches are shown, alongside the full answer." :
      health ? (health.retrieval === "hybrid" ? "MiniLM + FAISS and keyword matching" : "Keyword matching") +
      (health.ollama_enabled ? " · Local Llama 3.1 selection with extractive fallback" : " · Extractive answers") : "Server status unavailable.")
  );
};
function official(p) {
  const link = make("a", "View official PDF");
  link.href = p.url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.append(icon("out"));
  return link;
}
function libraryDialog() {
  if (busy) return;
  hideDrawer();
  const body = show("Source library");
  body.append(make("p", "Choose one source for your questions."));
  for (const [id, name] of files) {
    const button = make("button", name, id === current.scope ? "selected" : "");
    button.prepend(icon(id === "library" ? "book" : "file"));
    button.setAttribute("aria-pressed", id === current.scope);
    button.onclick = () => {
      current.scope = id;
      modal.close();
      refresh();
      field.focus();
    };
    body.append(button);
  }
  if (health?.uploads) {
    const upload = make("button", "Upload PDF");
    upload.prepend(icon("clip"));
    upload.onclick = uploadDialog;
    body.append(upload);
  }
  if (!notes.length) return;
  body.append(make("p", "Library · English article summaries from " + notes[0].source));
  for (const note of notes) {
    const row = make("details");
    row.append(make("summary", "Art. " + note.article + " · " + note.title),
      make("p", note.content), official(note));
    body.append(row);
  }
}
$("#scope").onclick = $("#library").onclick = libraryDialog;

function uploadDialog() {
  const body = show("Upload a PDF");
  const button = make("button", "Choose a file or drop it here");
  button.prepend(icon("clip"));
  button.onclick = () => $("#pdf").click();
  button.ondragover = event => event.preventDefault();
  button.ondrop = event => {
    event.preventDefault();
    upload(event.dataTransfer.files[0]);
  };
  body.append(make("p", "Text PDFs only · 5 MB maximum · Up to 50 pages. Scanned pages are skipped."),
    make("p", "Choose a non-sensitive document. Extracted passages are kept temporarily in server memory. Access expires after 30 minutes or sooner if the cache fills."), button);
}
$("#attach").onclick = uploadDialog;
$("#pdf").onchange = event => {
  upload(event.target.files[0]);
  event.target.value = "";
};
async function upload(file) {
  if (!file || busy) return;
  modal.close();
  if (!/\.pdf$/i.test(file.name) || file.size > 5 * 1024 * 1024) {
    $("#status").textContent = "Choose a PDF of 5 MB or less.";
    return;
  }
  lock(true);
  $("#status").textContent = "Reading and indexing the PDF…";
  const data = new FormData();
  data.append("file", file);
  try {
    const doc = await request("/api/documents/upload", {method:"POST", body:data});
    files.set(doc.document_id, doc.filename);
    current.scope = doc.document_id;
    $("#status").textContent = doc.chunk_count + (doc.chunk_count === 1 ? " passage" : " passages") +
      " indexed · " + doc.page_count + (doc.page_count === 1 ? " page" : " pages");
    refresh();
  } catch (err) {
    $("#status").textContent = err.message;
  } finally {
    lock(false);
  }
}

const prompts = [
  ["file", "Termination", "How long is the notice period?"],
  ["calendar", "Annual leave", "How much annual leave do I get?"],
  ["clock", "Working hours", "What are the standard working hours?"],
  ["case", "Gratuity", "How is end-of-service gratuity calculated?"]
];
for (const [symbol, topic, question] of prompts) {
  const card = make("button");
  const tile = make("span", "", "tile");
  tile.append(icon(symbol));
  const label = make("span");
  label.append(make("strong", topic), question);
  card.append(tile, label, icon("out"));
  card.onclick = () => { field.value = question; $("form").requestSubmit(); };
  $("#cards").append(card);
}

function refresh() {
  const active = current.turns.length > 0;
  const pdf = current.scope !== "library";
  $("main").classList.toggle("active", active);
  $("#welcome").hidden = active;
  $("#suggestions").hidden = active || pdf;
  feed.hidden = !active;
  $("#sourceName").textContent = files.get(current.scope);
  $("#scope").title = files.get(current.scope);
  field.placeholder = pdf ? "Ask about your selected PDF…" : "Ask a question about UAE labour law…";
  $("h1").hidden = pdf;
  $("#welcome p").textContent = pdf ? "Ask about your PDF. Answers include the page and supporting passage." :
    "Get answers grounded in legal sources, with references you can check.";
  $("#history").replaceChildren();
  if (!tabs.length) $("#history").append(make("p", "No chats yet"));
  for (const tab of tabs) {
    const btn = make("button", "", current === tab ? "current" : "");
    btn.title = tab.turns[0].question;
    btn.append(icon("chat"), make("span", btn.title));
    btn.onclick = () => openChat(tab);
    $("#history").append(btn);
  }
}

function renderTurn({question, result, scope}) {
  const user = make("div", question, "user");
  const reply = make("article", "", "reply");
  const identity = make("div", "LexAEON", "identity");
  const logo = make("img");
  logo.src = "/static/mark.svg";
  logo.alt = "";
  identity.prepend(logo);
  const answer = make("p", result?.answer || "Searching the selected source…");
  if (result?.context && result.context.includes(result.answer)) {
    const start = result.context.indexOf(result.answer);
    answer.replaceChildren(result.context.slice(0, start), make("mark", result.answer),
      result.context.slice(start + result.answer.length));
  }
  reply.append(identity, answer);
  feed.append(user, reply);
  if (!result) return;
  const source = result.sources[0];
  if (source) {
    const panel = make("details", "", "evidence");
    const orig = source.article ? "Article " + source.article + " · " + source.title : source.title || "PDF passage";
    panel.append(make("summary", orig + " · Page " + source.page));
    if (source.quote) panel.append(make("p", "“" + source.quote + "”"));
    else if (!source.article) panel.append(make("p", source.content));
    else panel.append(make("p", "Summary of " + source.source + ". Check the original wording and exceptions in the official text."));
    if (source.url) panel.append(official(source));
    panel.open = true;
    reply.append(panel);
    reply.append(make("div", source.source + (source.article ? " · Article summary" : ""), "meta"));
  } else {
    reply.append(make("div", "Searched in " + files.get(scope) + ". Try a narrower question or change sources.", "meta"));
  }
  const meta = make("div", result.mode === "flan-t5" ? "FLAN-T5 · Source-matched phrase" :
    result.mode === "ollama" ? "Llama 3.1 · Passage selection" :
    source ? "Extractive answer" : "Insufficient evidence", "meta");
  const copy = make("button", "Copy");
  copy.prepend(icon("copy"));
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText((result.context || result.answer) + (source ? "\n\n" + source.source +
        (source.article ? " · Article " + source.article + " (summary)" : "") + " · Page " + source.page +
        (source.url ? "\n" + source.url : "") : "") + "\nGeneral information only. Not legal advice.");
      copy.textContent = "Copied";
    } catch { copy.textContent = "Select text to copy"; }
  };
  meta.append(copy);
  reply.append(meta);
}

function openChat(tab = {scope:"library", turns:[]}) {
  if (busy) return;
  hideDrawer();
  current = tab;
  $("#status").textContent = field.value = "";
  refresh();
  feed.replaceChildren();
  current.turns.forEach(renderTurn);
  feed.scrollTop = feed.scrollHeight;
}
$("#new").onclick = () => { openChat(); field.focus(); };
function lock(value) {
  busy = value;
  for (const el of document.querySelectorAll("#new,#library,#attach,#scope,#send,#cards button,#history button")) {
    el.disabled = value;
  }
  field.readOnly = value;
}
field.onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    $("form").requestSubmit();
  }
};
$("form").onsubmit = async event => {
  event.preventDefault();
  const question = field.value.trim();
  if (!question || busy) return;
  const turn = {question, scope:current.scope};
  $("#status").textContent = field.value = "";
  current.turns.push(turn);
  if (current.turns.length === 1) tabs.unshift(current);
  refresh();
  lock(true);
  renderTurn(turn);
  feed.scrollTop = feed.scrollHeight;
  try {
    turn.result = await request("/api/chat/message", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({message:question, conversation_id:current.id, document_ids:[turn.scope]})
    });
    current.id = turn.result.conversation_id;
    feed.lastChild.remove();
    feed.lastChild.remove();
    renderTurn(turn);
    const lastQuestion = feed.children[feed.children.length - 2];
    feed.scrollTop = current.turns.length === 1 ? 0 :
      feed.scrollTop + lastQuestion.getBoundingClientRect().top - feed.getBoundingClientRect().top - 12;
  } catch (err) {
    current.turns.pop();
    if (!current.turns.length) tabs.shift();
    feed.lastChild.remove();
    feed.lastChild.remove();
    refresh();
    field.value = question;
    $("#status").textContent = err.message;
  } finally {
    lock(false);
  }
};

setSidebar(!mobile.matches);
openChat();
Promise.all([request("/health"), request("/api/documents")]).then(([config, library]) => {
  health = config;
  notes = library;
  $("#count").textContent = health.articles;
  $("#attach").hidden = !health.uploads;
}).catch(err => { $("#status").textContent = err.message; });
