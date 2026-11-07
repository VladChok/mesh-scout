"use strict";

(() => {
  const model = JSON.parse(atob(document.querySelector("#payload").content.textContent));
  const areas = new Map(model.candidates.map(candidate => [candidate.id, candidate]));
  const choices = new Map();
  const viewButtons = Array.from(document.querySelectorAll("[data-view]"));
  const masks = Array.from(document.querySelectorAll("[data-mask]"));
  const cards = Array.from(document.querySelectorAll("[data-area]"));
  const save = document.querySelector("#save");
  const feedback = document.querySelector("#feedback");
  const confirmAll = document.querySelector("#confirm-all");
  const rejectAll = document.querySelector("#reject-all");
  let ready = false;
  let exported = false;

  function show(view) {
    if (!ready) return;
    for (const mask of masks) mask.hidden = view !== "all" && mask.dataset.mask !== view;
    for (const button of viewButtons) {
      const selected = button.dataset.view === view;
      button.setAttribute("aria-pressed", String(selected));
      if (selected) document.querySelector("#view-name").textContent = button.textContent;
    }
  }

  function refresh() {
    const locked = !ready || exported;
    for (const card of cards) {
      const choice = choices.get(card.dataset.area);
      for (const button of card.querySelectorAll("[data-choice]")) {
        button.disabled = locked;
        if (button.dataset.choice === "clear") button.hidden = !choice || locked;
        else button.setAttribute("aria-pressed", String(choice === button.dataset.choice));
      }
    }
    const confirmed = Array.from(choices.values()).filter(choice => choice === "confirm").length;
    document.querySelector("#summary").textContent =
      `Принято ${confirmed} · отклонено ${choices.size - confirmed} · без решения ${areas.size - choices.size}`;
    confirmAll.disabled = rejectAll.disabled = locked || areas.size === 0;
    save.disabled = locked || choices.size === 0;
  }

  for (const button of viewButtons) button.addEventListener("click", () => show(button.dataset.view));
  for (const card of cards) {
    card.addEventListener("click", event => {
      const button = event.target.closest("button[data-choice]");
      if (!ready || exported || !button || button.disabled) return;
      if (button.dataset.choice === "clear") choices.delete(card.dataset.area);
      else choices.set(card.dataset.area, button.dataset.choice);
      refresh();
    });
  }

  function setAll(choice) {
    if (!ready || exported) return;
    for (const id of areas.keys()) choices.set(id, choice);
    refresh();
  }
  confirmAll.addEventListener("click", () => setAll("confirm"));
  rejectAll.addEventListener("click", () => setAll("reject"));

  save.addEventListener("click", () => {
    if (!ready || exported || choices.size === 0) return;
    const regions = [];
    for (const candidate of areas.values()) {
      const decision = choices.get(candidate.id);
      if (!decision) continue;
      const loops = decision === "confirm" ? [candidate.label === "EYE" ? "eye_loop" : "mouth_loop"] : [];
      for (const scope of candidate.regions) {
        regions.push({region: scope.region, faces: scope.faces, label: candidate.label,
          decision, protect: false, intentional_asymmetry: false, loops});
      }
    }
    const result = {schema: "semantic-decisions/v1", analysis_sha256: model.analysis_sha256,
      snapshot_sha256: model.snapshot_sha256, regions, symmetry: []};
    let url;
    try {
      const blob = new Blob([JSON.stringify(result, null, 2) + "\n"], {type: "application/json"});
      url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "semantic-decisions.json";
      exported = true;
      refresh();
      document.body.append(link);
      try { link.click(); } finally { link.remove(); }
      feedback.textContent = "Скачивание файла решений началось.";
    } catch {
      exported = false;
      refresh();
      feedback.textContent = "Не удалось подготовить файл решений.";
    } finally {
      if (url) window.setTimeout(() => URL.revokeObjectURL(url), 30000);
    }
  });

  Promise.all([document.querySelector("#front"), ...masks].map(image => image.decode())).then(() => {
    ready = true;
    for (const button of viewButtons) button.disabled = !areas.size && button.dataset.view !== "front";
    show(areas.size ? "all" : "front");
    refresh();
    document.documentElement.dataset.ready = "yes";
  }).catch(() => {
    document.documentElement.dataset.ready = "error";
    feedback.textContent = "Не удалось отобразить исходные изображения.";
  });
})();
