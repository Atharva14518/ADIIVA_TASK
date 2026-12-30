const $ = id => document.getElementById(id);
let reader, topic, records = new Map();
try {
  reader = localStorage.getItem("atlas-reader") || crypto.randomUUID();
  localStorage.setItem("atlas-reader", reader);
} catch {
  reader = "guest-" + Math.random().toString(36).slice(2);
}
async function json(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) throw Error("request");
  return response.json();
}
async function showFact() {
  const query = new URLSearchParams({topic, reader_id:reader, age_band:$("age").value, safety:"strict"});
  const {facts} = await json("/facts?" + query);
  if (!facts.length) {
    $("status").textContent = "You’ve reached the end for this topic and age group. Try another topic above.";
    return;
  }
  const fact = facts[0];
  $("fact").textContent = fact.text;
  const record = records.get(fact.id);
  $("proof").hidden = !record;
  $("proof").open = false;
  if (record) {
    const e = record.evidence;
    $("evidence").textContent = record.route === "comparison"
      ? (record.key === "spin-year"
        ? `One turn takes ${e.left.toFixed(2)} Earth days. One trip around the Sun takes ${e.right.toFixed(2)} Earth days.`
        : `One turn on ${topic} takes ${e.left} hours. One turn on Earth takes ${e.right} hours.`)
      : record.quote;
    $("source").href = record.url;
  }
  $("status").textContent = "";
  $("card").hidden = false;
  $("next").hidden = false;
}
async function explore(newTopic) {
  const controls = document.querySelectorAll("button, input, select");
  for (const c of controls) c.disabled = true;
  $("reading").hidden = false;
  $("card").hidden = $("next").hidden = true;
  $("section-title").textContent = newTopic || topic;
  $("status").textContent = newTopic ? "Checking facts and sources…" : "Finding your next fact…";
  $("section-title").focus();
  try {
    if (newTopic) {
      const result = await json("/generate", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({topic:newTopic})});
      topic = result.topic;
      $("section-title").textContent = topic;
      records = new Map(result.kept.map(r=>[r.id,r]));
      if (!records.size) {
        $("status").textContent = "No verified facts are available for this topic yet. Try Venus or octopus.";
        return;
      }
    }
    await showFact();
  } catch {
    $("status").textContent = "The catalogue couldn’t load. Please try exploring the topic again.";
  } finally {
    for (const c of controls) c.disabled = false;
  }
}
$("search").onsubmit = event => {
  event.preventDefault();
  const value = $("topic").value.trim();
  if (value) explore(value);
};
for (const button of document.querySelectorAll(".suggestions button")) button.onclick = () => {
  $("topic").value = button.textContent;
  explore(button.textContent);
};
$("next").onclick = () => explore();
$("age").onchange = () => { if (topic) explore(topic); };
