const $ = id => document.getElementById(id);
let reader, topic, currentId, history, reviewIndex = 0;
let records = new Map();
try {
  reader = localStorage.getItem("atlas-reader") || crypto.randomUUID();
  localStorage.setItem("atlas-reader", reader);
} catch {
  reader = "guest-" + Math.random().toString(36).slice(2);
}
async function json(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) throw Error("request failed");
  return response.json();
}
function query() {
  return new URLSearchParams({topic, reader_id:reader, age_band:$("age").value});
}
async function render(id) {
  const record = records.get(id) || (await json("/audit/"+id)).record;
  currentId = id;
  $("fact").textContent = record.text;
  $("proof").hidden = false;
  $("proof").open = false;
  const e = record.evidence;
  $("evidence").textContent = record.route === "comparison"
    ? (record.key === "spin-year"
      ? `One turn takes ${e.left.toFixed(2)} Earth days. One trip around the Sun takes ${e.right.toFixed(2)} Earth days.`
      : `One turn on ${topic} takes ${e.left} hours. One turn on Earth takes ${e.right} hours.`)
    : record.quote;
  $("source").href = record.url;
  $("card").hidden = false;
}
async function refresh(action) {
  history = await json("/reading-progress?" + query());
  if (!history.seen.includes(currentId)) {
    currentId = null;
    $("card").hidden = true;
  }
  if (action === "review" && history.seen.length) {
    await render(history.seen[reviewIndex++ % history.seen.length]);
  } else if (history.unread.length && (!currentId || action === "next")) {
    const {facts} = await json("/facts?" + query());
    if (facts.length) {
      await render(facts[0].id);
      history.unread = history.unread.filter(id=>id !== currentId);
      history.seen.push(currentId);
    }
  }
  const count = history.seen.length + history.unread.length;
  $("status").textContent = count
    ? `${history.seen.length} of ${count} checked facts read · ${history.unread.length} left for ages ${$("age").value.replace("-","–")}`
    : "No checked facts fit this age group yet. You can change the age or explore another topic.";
  $("next").hidden = !history.unread.length;
  $("review").hidden = !history.seen.length || (history.seen.length === 1 && Boolean(currentId));
}
async function explore(action, newTopic) {
  const controls = document.querySelectorAll("button,input,select");
  for (const c of controls) c.disabled = true;
  $("reading").hidden = false;
  try {
    if (action === "search") {
      $("status").textContent = "Finding sources and checking facts…";
      $("section-title").textContent = newTopic;
      $("section-title").focus();
      $("card").hidden = $("next").hidden = $("review").hidden = true;
      const result = await json("/generate", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({topic:newTopic})});
      if (topic !== result.topic) currentId = null;
      topic = result.topic;
      $("section-title").textContent = topic;
      records = new Map(result.kept.map(r=>[r.id,r]));
      if (!records.size) {
        if (result.held?.length || result.retrieval.includes("held")) {
          $("status").textContent = "Verification is waiting for the free provider. Your progress is saved; try this topic again shortly.";
          return;
        }
        currentId = null;
        $("status").textContent = result.retrieval.includes("ambiguous")
          ? "That name has several meanings. Add a detail, such as “Mercury planet”."
          : "We couldn’t verify a fact for this search. Try a more specific name or spelling.";
        return;
      }
      if (currentId && records.has(currentId)) await render(currentId);
    }
    await refresh(action);
  } catch {
    $("status").textContent = "The catalogue couldn’t load. Please try your search again.";
  } finally {
    for (const c of controls) c.disabled = false;
  }
}
$("search").onsubmit = event => {
  event.preventDefault();
  if ($("topic").value.trim()) explore("search", $("topic").value.trim());
};
async function suggestions() {
  const container = document.querySelector(".suggestions");
  try {
    const topics = await json("/topics?"+new URLSearchParams({age_band:$("age").value}));
    container.replaceChildren(...topics.map(name => {
      const button = document.createElement("button");
      button.textContent = name;
      button.onclick = () => { $("topic").value = name; explore("search", name); };
      return button;
    }));
  } catch { container.replaceChildren(); }
}
suggestions();
$("next").onclick = () => explore("next");
$("review").onclick = () => explore("review");
$("age").onchange = () => { suggestions(); if (topic) explore("filter"); };
