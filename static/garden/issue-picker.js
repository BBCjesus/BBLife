const picker = document.querySelector("[data-plant-picker]");
const panels = picker.querySelectorAll("[data-plant-source]");
const search = picker.querySelector("#plant-search");
const results = picker.elements.search_species;
const choices = Array.from(results.options);

function showSource() {
  for (const panel of panels) {
    const active = panel.dataset.plantSource === picker.elements.source.value;
    panel.style.display = active ? "" : "none";
    for (const input of panel.querySelectorAll("input, select")) {
      input.disabled = !active;
    }
  }
}

picker.addEventListener("change", (event) => {
  if (event.target.name === "source") showSource();
});

search.addEventListener("input", () => {
  const query = search.value.trim().toLowerCase();
  const selected = results.value;
  const matches = choices.slice(1).filter((option) =>
    option.text.includes(query) || option.value.includes(query)
  );
  results.replaceChildren(choices[0], ...matches);
  results.value = matches.some((option) => option.value === selected) ? selected : "";
  picker.querySelector("[data-search-status]").textContent =
    matches.length ? "" : "百科里没找到，可以切换到手动填写。";
});

showSource();
