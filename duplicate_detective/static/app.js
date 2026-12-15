const $ = (id) => document.getElementById(id);
const percent = (n) => `${Math.round(n * 100)}%`;
let report = null;
let latest = 0; // ignore replies that arrive after a newer request

// Everything on this page comes from scanned code, so it is only ever added as text.
function el(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children);
  return node;
}

async function api(url, body) {
  const options = body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ workspace: $("workspace").value, ...body }),
  };
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

const route = (e) => el("span", "route", el("span", "method", e.method), ` ${e.path}`);
const sameKey = (field) => field.toLowerCase().replace(/[^a-z0-9]/g, "");

async function load(resetThreshold) {
  const ticket = ++latest;
  const query = new URLSearchParams({ workspace: $("workspace").value });
  if (!resetThreshold) query.set("threshold", $("threshold").value);
  try {
    const data = await api(`/api/report?${query}`);
    if (ticket !== latest) return;
    report = data;
  } catch (error) {
    if (ticket === latest) $("summary").textContent = `Scan failed: ${error.message}`;
    return;
  }
  $("threshold").value = report.threshold;
  $("threshold-value").textContent = percent(report.threshold);
  const count = report.groups.length;
  $("summary").textContent =
    `${report.endpoints.length} endpoints in ${report.repos.length} repositories. ` +
    (count ? `${count} likely duplicate ${count === 1 ? "group" : "groups"}.` : "No duplicates at this threshold.");
  $("groups").replaceChildren(...report.groups.map(groupButton));
  if (count) select(0);
  else $("detail").replaceChildren();
}

function groupButton(group, position) {
  const members = group.members.map((i) => report.endpoints[i]);
  const button = el("button", "group", el("span", "score", percent(group.score)),
    ...members.map(route), el("span", "repo", members.map((m) => m.repo).join(", ")));
  button.type = "button";
  button.onclick = () => {
    select(position);
    if (matchMedia("(max-width: 800px)").matches) $("detail").scrollIntoView();
  };
  return button;
}

function select(position) {
  [...$("groups").children].forEach((b, i) => b.setAttribute("aria-pressed", i === position));
  const group = report.groups[position];
  const members = group.members.map((i) => report.endpoints[i]);
  const counts = {};
  for (const m of members)
    for (const key of new Set([...m.inputs, ...m.outputs].map(sameKey))) counts[key] = (counts[key] || 0) + 1;

  $("detail").replaceChildren(
    el("h2", "", `${members.length} endpoints that may do the same job`),
    el("p", "note", "Highlighted fields appear in more than one of them."),
    el("div", "cards", ...members.map((m) => card(m, counts))),
    ...group.pairs.map(pairView));
}

function card(e, counts) {
  const fields = [...new Set([...e.inputs, ...e.outputs])];
  return el("div", "card",
    el("strong", "", e.repo), el("br"), route(e),
    el("p", "", e.summary || "No description in the code."),
    el("div", "", ...fields.map((f) => el("span", counts[sameKey(f)] > 1 ? "field shared" : "field", f))),
    el("span", "note", e.line ? `${e.file}:${e.line}` : e.file));
}

function pairView(pair) {
  const [a, b] = [report.endpoints[pair.a], report.endpoints[pair.b]];
  const bars = [["Meaning", "semantic"], ["Path words", "path"], ["Fields", "fields"]].flatMap(([label, key]) => {
    const fill = el("i");
    fill.style.width = percent(pair.signals[key]);
    return [el("span", "", label), el("span", "bar", fill), el("span", "", percent(pair.signals[key]))];
  });
  const answer = el("div", "explain");
  const button = el("button", "", "Explain this match");
  button.type = "button";
  button.onclick = async () => {
    button.disabled = true;
    try {
      const reply = await api("/api/explain", { a: pair.a, b: pair.b });
      const by = reply.source === "llm" ? `Written by the language model. Verdict: ${reply.verdict}.` : "Written from the scores, without a language model.";
      answer.replaceChildren(el("p", "", reply.reason), el("p", "", reply.suggestion), el("p", "note", reply.note ? `${by} ${reply.note}.` : by));
    } catch (error) {
      button.disabled = false;
      answer.replaceChildren(button, el("p", "", `Could not explain this pair: ${error.message}`));
    }
  };
  answer.append(button);
  return el("div", "pair", el("strong", "", `${a.repo} and ${b.repo}: ${percent(pair.score)}`),
    el("div", "signals", ...bars), answer);
}

let timer;
$("threshold").oninput = () => {
  $("threshold-value").textContent = percent($("threshold").value);
  clearTimeout(timer);
  timer = setTimeout(() => load(false), 150);
};
$("workspace").onchange = () => { $("results").replaceChildren(); load(true); };
$("search").onsubmit = async (event) => {
  event.preventDefault();
  const query = $("query").value.trim();
  if (!query) return $("query").focus();
  try {
    const { results } = await api("/api/search", { query });
    $("results").replaceChildren(...(results.length
      ? results.map((r) => el("li", "", el("strong", "", percent(r.score)), el("span", "repo", r.endpoint.repo), route(r.endpoint)))
      : [el("li", "", "Nothing similar found.")]));
  } catch (error) {
    $("results").replaceChildren(el("li", "", `Search failed: ${error.message}`));
  }
};
load(true);
