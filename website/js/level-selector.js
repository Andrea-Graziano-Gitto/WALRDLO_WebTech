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

  imageEl.addEventListener("error", () => {
    if (!imageEl.dataset.fallbackApplied) {
      imageEl.dataset.fallbackApplied = "true";
      imageEl.src = "../../landscape_iso.png";
    }
  });

  function selectLevel(level) {
    selectedLevel = level;

    titleEl.textContent = `Level ${level.number} - ${level.name}`;
    sizeEl.textContent = level.size;
    crowdEl.textContent = level.crowd;
    rewardEl.textContent = level.reward;
    delete imageEl.dataset.fallbackApplied;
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
    const params = new URLSearchParams({ level: String(selectedLevel.id) });
    if (selectedLevel.seed) {
      params.set("seed", String(selectedLevel.seed));
    }
    window.location.href = `${WALRDLO_SELECTOR_CONFIG.gameRoute}?${params.toString()}`;
  });

  const loadLevels = window.walrdloApi
    ? window.walrdloApi.getLevels().catch(() =>
        fetch(WALRDLO_SELECTOR_CONFIG.levelsEndpoint, { cache: "no-store" }).then((res) => {
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          return res.json();
        })
      )
    : fetch(WALRDLO_SELECTOR_CONFIG.levelsEndpoint, { cache: "no-store" }).then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      });

  loadLevels
    .then((data) => {
      const items = Array.isArray(data.levels) ? data.levels : [];
      initLevels(items);
    })
    .catch((err) => {
      console.error("Failed to load levels:", err);
      titleEl.textContent = "Unable to load levels";
    });
})();
