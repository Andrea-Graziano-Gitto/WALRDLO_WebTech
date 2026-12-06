(() => {
  /* Tunable routes and API/JSON endpoints for future Flask + SQLite integration. */
  const WALRDLO_SELECTOR_CONFIG = {
    levelsEndpoint: "../data/levels.json",
    gameRoute: "./game.html",
    homeRoute: "./index.html"
  };

  const trackEl = document.getElementById("walrdlo-level-track");
  const titleEl = document.getElementById("walrdlo-level-title");
  const sizeEl = document.getElementById("walrdlo-level-size");
  const crowdEl = document.getElementById("walrdlo-level-crowd");
  const rewardEl = document.getElementById("walrdlo-level-reward");
  const imageEl = document.getElementById("walrdlo-level-image");
  const startBtn = document.getElementById("walrdlo-level-start");

  let levels = [];
  let selectedLevel = null;

  const FALLBACK_LEVELS = [
    { id: 1, number: 1, name: "Quiet Harbor", size: "Size 10x10", crowd: "Crowd Low", reward: "+5 coins", status: "completed", image: "../../landscape_iso.png" },
    { id: 2, number: 2, name: "Sunny Square", size: "Size 12x12", crowd: "Crowd Low", reward: "+8 coins", status: "completed", image: "../../landscape_iso.png" },
    { id: 3, number: 3, name: "Market Street", size: "Size 14x14", crowd: "Crowd Medium", reward: "+10 coins", status: "completed", image: "../../landscape_iso.png" },
    { id: 4, number: 4, name: "Old Station", size: "Size 16x16", crowd: "Crowd Medium", reward: "+12 coins", status: "completed", image: "../../landscape_iso.png" },
    { id: 5, number: 5, name: "Canal District", size: "Size 18x18", crowd: "Crowd Medium", reward: "+12 coins", status: "completed", image: "../../landscape_iso.png" },
    { id: 6, number: 6, name: "Central Park", size: "Size 18x18", crowd: "Crowd High", reward: "+14 coins", status: "completed", image: "../../landscape_iso.png" },
    { id: 7, number: 7, name: "Friendly City", size: "Size 20x20", crowd: "Crowd High", reward: "+15 coins", status: "available", image: "../../landscape_iso.png" },
    { id: 8, number: 8, name: "Neon Crossing", size: "Size 22x22", crowd: "Crowd High", reward: "+20 coins", status: "locked", image: "../../landscape_iso.png" },
    { id: 9, number: 9, name: "Grand Terminal", size: "Size 24x24", crowd: "Crowd Extreme", reward: "+25 coins", status: "locked", image: "../../landscape_iso.png" },
    { id: 10, number: 10, name: "Skyline Plaza", size: "Size 26x26", crowd: "Crowd Extreme", reward: "+30 coins", status: "locked", image: "../../landscape_iso.png" }
  ];

  function selectLevel(level) {
    selectedLevel = level;

    titleEl.textContent = `Level ${level.number} - ${level.name}`;
    sizeEl.textContent = level.size;
    crowdEl.textContent = level.crowd;
    rewardEl.textContent = level.reward;
    imageEl.src = level.image;
    imageEl.alt = `Level ${level.number} - ${level.name} preview`;

    const isLocked = level.status === "locked";
    startBtn.disabled = isLocked;
    startBtn.textContent = isLocked ? "Locked" : "Start Level";

    trackEl.querySelectorAll(".walrdlo-level-pill").forEach((btn) => {
      const isCurrent = Number(btn.dataset.levelId) === level.id;
      btn.classList.toggle("is-selected", isCurrent);
      btn.setAttribute("aria-selected", String(isCurrent));
    });
  }

  function renderTrack(items) {
    trackEl.innerHTML = "";

    items.forEach((level, index) => {
      if (index > 0) {
        const dots = document.createElement("span");
        dots.className = "walrdlo-level-dots";
        dots.setAttribute("aria-hidden", "true");
        dots.textContent = ". . .";
        trackEl.appendChild(dots);
      }

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `walrdlo-level-pill walrdlo-level-pill--${level.status}`;
      btn.dataset.levelId = String(level.id);
      btn.setAttribute("role", "option");
      btn.setAttribute("aria-selected", "false");

      if (level.status === "locked") {
        btn.disabled = true;
        btn.setAttribute("aria-label", `Level ${level.number} (Locked)`);
      } else if (level.status === "completed") {
        btn.setAttribute("aria-label", `Level ${level.number} (Completed)`);
      } else {
        btn.setAttribute("aria-label", `Level ${level.number} (Available)`);
      }

      const label = document.createElement("span");
      label.className = "walrdlo-level-pill__label";
      label.textContent = "Level";

      const num = document.createElement("span");
      num.className = "walrdlo-level-pill__num";
      num.textContent = String(level.number);

      btn.append(label, num);
      btn.addEventListener("click", () => selectLevel(level));
      trackEl.appendChild(btn);
    });
  }

  function initLevels(items) {
    levels = items;
    if (!levels.length) return;
    renderTrack(levels);
    const initial =
      levels.find((lvl) => lvl.status === "available") || levels[0];
    selectLevel(initial);
  }

  startBtn.addEventListener("click", () => {
    if (!selectedLevel || selectedLevel.status === "locked") return;
    window.location.href = `${WALRDLO_SELECTOR_CONFIG.gameRoute}?level=${encodeURIComponent(selectedLevel.id)}`;
  });

  fetch(WALRDLO_SELECTOR_CONFIG.levelsEndpoint)
    .then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    })
    .then((data) => {
      const items = Array.isArray(data.levels) ? data.levels : [];
      initLevels(items.length ? items : FALLBACK_LEVELS);
    })
    .catch(() => {
      initLevels(FALLBACK_LEVELS);
    });
})();
