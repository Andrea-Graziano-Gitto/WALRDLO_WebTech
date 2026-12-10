(() => {
  /* Tunable routes and API/JSON endpoints for future Flask + SQLite integration. */
  const WALRDLO_SELECTOR_CONFIG = {
    levelsEndpoint: "../data/levels.json",
    gameRoute: "./game.html",
    homeRoute: "./index.html"
  };

  const $trackEl = $("#walrdlo-level-track");
  const $titleEl = $("#walrdlo-level-title");
  const $sizeEl = $("#walrdlo-level-size");
  const $crowdEl = $("#walrdlo-level-crowd");
  const $rewardEl = $("#walrdlo-level-reward");
  const $imageEl = $("#walrdlo-level-image");
  const $startBtn = $("#walrdlo-level-start");
  const $timeEl = $("#walrdlo-level-time");

  let levels = [];
  let selectedLevel = null;

  $imageEl.on("error", () => {
    if (!$imageEl.data("fallbackApplied")) {
      $imageEl.data("fallbackApplied", "true");
      $imageEl.attr("src", "../../landscape_iso.png");
    }
  });

  function formatTime(seconds) {
    if (!Number.isSafeInteger(seconds) || seconds < 0) return "--:--:--";

    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const remainingSeconds = seconds % 60;
    return [hours, minutes, remainingSeconds]
      .map((value) => String(value).padStart(2, "0"))
      .join(":");
  }

  function selectLevel(level) {
    selectedLevel = level;

    $titleEl.text(`Level ${level.number} - ${level.name}`);
    $sizeEl.text(level.size);
    $crowdEl.text(level.crowd);
    $rewardEl.text(level.reward);
    const recordedTime = formatTime(level.best_time_seconds);
    $timeEl.text(recordedTime);
    $timeEl.attr(
      "aria-label",
      recordedTime === "--:--:--" ? "No recorded level time" : `Recorded level time: ${recordedTime}`
    );
    $imageEl.removeData("fallbackApplied");
    $imageEl.attr("src", level.image);
    $imageEl.attr("alt", `Level ${level.number} - ${level.name} preview`);

    const isLocked = level.status === "locked";
    $startBtn.prop("disabled", isLocked);
    $startBtn.text(isLocked ? "Locked" : "Start Level");

    $trackEl.find(".walrdlo-level-pill").each((_, btn) => {
      const $btn = $(btn);
      const isCurrent = Number($btn.data("levelId")) === level.id;
      $btn.toggleClass("is-selected", isCurrent);
      $btn.attr("aria-selected", String(isCurrent));
    });
  }

  function renderTrack(items) {
    $trackEl.empty();

    items.forEach((level, index) => {
      if (index > 0) {
        const $dots = $("<span>", {
          class: "walrdlo-level-dots",
          "aria-hidden": "true",
          text: ". . ."
        });
        $trackEl.append($dots);
      }

      const $btn = $("<button>", {
        type: "button",
        class: `walrdlo-level-pill walrdlo-level-pill--${level.status}`,
        "data-level-id": String(level.id),
        role: "option",
        "aria-selected": "false"
      });

      if (level.status === "locked") {
        $btn.prop("disabled", true);
        $btn.attr("aria-label", `Level ${level.number} (Locked)`);
      } else if (level.status === "completed") {
        $btn.attr("aria-label", `Level ${level.number} (Completed)`);
      } else {
        $btn.attr("aria-label", `Level ${level.number} (Available)`);
      }

      const $label = $("<span>", {
        class: "walrdlo-level-pill__label",
        text: "Level"
      });

      const $num = $("<span>", {
        class: "walrdlo-level-pill__num",
        text: String(level.number)
      });

      $btn.append($label, $num);
      $btn.on("click", () => selectLevel(level));
      $trackEl.append($btn);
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

  $startBtn.on("click", () => {
    if (!selectedLevel || selectedLevel.status === "locked") return;
    const params = new URLSearchParams({
      level: String(selectedLevel.id),
      source: "story"
    });
    if (selectedLevel.seed) {
      params.set("seed", String(selectedLevel.seed));
    }
    window.location.href = `${WALRDLO_SELECTOR_CONFIG.gameRoute}?${params.toString()}`;
  });

  const fetchFallback = () =>
    $.ajax({
      url: WALRDLO_SELECTOR_CONFIG.levelsEndpoint,
      method: "GET",
      dataType: "json",
      cache: false
    });

  const loadLevels = window.walrdloApi
    ? window.walrdloApi.getLevels().catch(fetchFallback)
    : fetchFallback();

  loadLevels
    .then((data) => {
      const items = Array.isArray(data.levels) ? data.levels : [];
      initLevels(items);
    })
    .catch((err) => {
      console.error("Failed to load levels:", err);
      $titleEl.text("Unable to load levels");
    });
})();