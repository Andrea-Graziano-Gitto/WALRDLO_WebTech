(() => {
  const config = {
    routes: {
      home: './index.html'
    },
    api: {
      baseUrl: '',
      sceneEndpoint: '/api/game/scene',
      startEndpoint: '/api/game/start'
    },
    assets: {
      placeholderImage: '../../landscape_iso.png',
      peopleJson: '../../landscape_iso_people.json',
      levelsDir: '../../assets/levels',
      logo: '../img/logo.svg'
    }
  };

  const $game = $('#walrdlo-game');
  if (!$game.length) return;

  const $viewport = $('#walrdlo-game-viewport');
  const $content = $('#walrdlo-game-content');
  const $image = $('#walrdlo-game-map');
  const $startButton = $('#walrdlo-game-start');
  const $startLabel = $startButton.find('span').first();
  const $timer = $('#walrdlo-game-timer');
  const $seedLabel = $('#walrdlo-game-seed');
  const $sceneTitle = $('#walrdlo-game-title');
  const $sceneName = $('#walrdlo-scene-name');
  const $status = $('#walrdlo-game-status');
  const $logoImage = $('.walrdlo-game-brand img').first();
  const $winWidget = $('#walrdlo-win-widget');
  const $winText = $('#walrdlo-win-text');
  const $winTime = $('#walrdlo-win-time');
  const $winNext = $('#walrdlo-win-next');
  const $dailyLeaderboard = $('#walrdlo-daily-leaderboard');
  const $dailyLeaderboardEntries = $('#walrdlo-daily-leaderboard-entries');
  const $negativeFeedback = $('#walrdlo-negative-feedback');
  const $hintZone = $('#walrdlo-hint-zone');
  const $helpButton = $('#walrdlo-help-button');

  if (!$viewport.length || !$content.length || !$image.length || !$startButton.length || !$startLabel.length || !$timer.length || !$seedLabel.length || !$sceneTitle.length || !$status.length) return;

  const game = $game[0];
  const viewport = $viewport[0];
  const content = $content[0];
  const image = $image[0];
  const startButton = $startButton[0];
  const timer = $timer[0];
  const winTime = $winTime[0];

  const urlParams = new URLSearchParams(window.location.search);
  const levelParam = urlParams.get('level');
  const sourceParam = urlParams.get('source');
  let mode = urlParams.get('mode') || (levelParam ? 'story' : 'daily');
  if ($helpButton.length && (levelParam || sourceParam === 'story' || mode === 'story')) {
    $helpButton.prop('hidden', true);
  }
  let startedAt = null;
  let usedHelp = false;
  let timerIntervalId = null;
  let scale = 1;
  let x = 0;
  let y = 0;
  let dragging = false;
  let pointerDownX = 0;
  let pointerDownY = 0;
  let pointerMoved = false;
  let pointerX = 0;
  let pointerY = 0;
  let peopleColliders = [];
  let sceneReady = false;
  let imageReady = false;
  let sceneSeed = '';
  let readyMessage = '';
  let negativeFeedbackTimeoutId = null;
  const DRAG_THRESHOLD_PX = 5;
  const HINT_ZONE_SIZE_RATIO = 0.4;

  function updateSceneName() {
    if (!$sceneName.length) return;
    const name = levelParam
      ? `Level ${levelParam}`
      : mode === 'infinite' || mode === 'endless'
        ? 'Endless'
        : 'Daily';
    $sceneName.text(name);
    if (!levelParam) $sceneTitle.text(`WALRDLO ${name} game`);
  }

  updateSceneName();

  $('.walrdlo-game-brand, .walrdlo-game-action--home').each(function () {
    $(this).attr('href', config.routes.home);
  });
  if ($logoImage.length) $logoImage.attr('src', config.assets.logo);
  if (levelParam) {
    $sceneTitle.text(`WALRDLO Level ${levelParam}`);
    document.title = `WALRDLO — Level ${levelParam}`;
  }

  function showStatus(message) {
    $status.text(message);
  }

  function clearHintZone() {
    $hintZone.prop('hidden', true).removeClass('is-visible').removeAttr('style');
  }

  function setLoading() {
    $game.attr('data-state', 'loading');
    clearHintZone();
    $startButton.prop('disabled', true);
    $startLabel.text('Level loading');
    $seedLabel.text('');
    sceneReady = false;
    imageReady = false;
    sceneSeed = '';
    usedHelp = false;
    peopleColliders = [];
  }

  function updateReadiness() {
    const hasTarget = peopleColliders.some(person => person.event === 'positive');
    if (!sceneReady || !imageReady || !hasTarget || !sceneSeed) return;

    $game.attr('data-state', 'ready');
    $startButton.prop('disabled', false);
    $startLabel.text('Tap to start the time');
    $seedLabel.text(`Seed : ${sceneSeed}`);
    showStatus(readyMessage);
  }

  function renderMap() {
    $content.css('transform', `translate(${x}px, ${y}px) scale(${scale})`);
  }

  function constrainCameraToViewport() {
    const scaledWidth = image.naturalWidth * scale;
    const scaledHeight = image.naturalHeight * scale;
    x = scaledWidth <= viewport.clientWidth
      ? (viewport.clientWidth - scaledWidth) / 2
      : Math.max(viewport.clientWidth - scaledWidth, Math.min(0, x));
    y = scaledHeight <= viewport.clientHeight
      ? (viewport.clientHeight - scaledHeight) / 2
      : Math.max(viewport.clientHeight - scaledHeight, Math.min(0, y));
  }

  function fitMap() {
    if (!image.naturalWidth || !image.naturalHeight || !viewport.clientWidth || !viewport.clientHeight) return;

    const width = viewport.clientWidth;
    const height = viewport.clientHeight;
    $content.css({
      width: `${image.naturalWidth}px`,
      height: `${image.naturalHeight}px`
    });
    scale = Math.min(width / image.naturalWidth, height / image.naturalHeight);
    x = (width - image.naturalWidth * scale) / 2;
    y = (height - image.naturalHeight * scale) / 2;
    renderMap();
  }

  function createSeededRandom(seed) {
    let state = 2166136261;
    for (let i = 0; i < seed.length; i++) {
      state = Math.imul(state ^ seed.charCodeAt(i), 16777619) >>> 0;
    }

    return () => {
      state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
      return state / 4294967296;
    };
  }

  function focusHintZone() {
    if (game.dataset.state !== 'active' || !image.naturalWidth || !image.naturalHeight) return false;
    const target = peopleColliders.find(person => person.event === 'positive');
    if (!target) return false;

    const width = image.naturalWidth * HINT_ZONE_SIZE_RATIO;
    const height = image.naturalHeight * HINT_ZONE_SIZE_RATIO;
    const halfWidth = width / 2;
    const halfHeight = height / 2;
    const radius = Math.min(halfWidth, halfHeight);
    const random = createSeededRandom(sceneSeed);
    const angle = random() * Math.PI * 2;
    const distance = radius * (0.5 + random() * 0.5);
    const targetX = target.cx;
    const targetY = (target.y1 + target.y2) / 2;
    const centerX = Math.max(halfWidth, Math.min(
      image.naturalWidth - halfWidth,
      targetX + Math.cos(angle) * distance
    ));
    const centerY = Math.max(halfHeight, Math.min(
      image.naturalHeight - halfHeight,
      targetY + Math.sin(angle) * distance
    ));
    const left = centerX - halfWidth;
    const top = centerY - halfHeight;

    $hintZone.css({
      left: `${left}px`,
      top: `${top}px`,
      width: `${width}px`,
      height: `${height}px`
    }).prop('hidden', false).addClass('is-visible');

    const viewportWidth = viewport.clientWidth;
    const viewportHeight = viewport.clientHeight;
    if (!viewportWidth || !viewportHeight) return false;
    scale = Math.max(0.1, Math.min(4, Math.min(
      viewportWidth * 0.62 / width,
      viewportHeight * 0.62 / height
    )));
    x = viewportWidth / 2 - (left + width / 2) * scale;
    y = viewportHeight / 2 - (top + height / 2) * scale;
    constrainCameraToViewport();
    renderMap();
    showStatus('Hint zone revealed. Explore the highlighted area.');
    return true;
  }

  function zoomAt(clientX, clientY, factor) {
    const rect = viewport.getBoundingClientRect();
    const pointX = clientX - rect.left;
    const pointY = clientY - rect.top;
    const nextScale = Math.max(0.1, Math.min(4, scale * factor));
    const ratio = nextScale / scale;

    x = pointX - (pointX - x) * ratio;
    y = pointY - (pointY - y) * ratio;
    scale = nextScale;
    renderMap();
  }

  function zoomAtCenter(factor) {
    const rect = viewport.getBoundingClientRect();
    zoomAt(rect.left + rect.width / 2, rect.top + rect.height / 2, factor);
  }

  function showLeaderboardMessage(message) {
    const $row = $('<tr>');
    $row.append($('<td>', { colspan: 2, text: message }));
    $dailyLeaderboardEntries.empty().append($row);
  }

  async function loadDailyLeaderboard() {
    if (!$dailyLeaderboardEntries.length) return;

    showLeaderboardMessage('Loading daily results…');
    try {
      if (!window.walrdloApi || typeof window.walrdloApi.getDailyLeaderboard !== 'function') {
        throw new Error('The daily leaderboard API is unavailable.');
      }

      const result = await window.walrdloApi.getDailyLeaderboard();
      if (!result || !Array.isArray(result.entries) || result.entries.some(entry =>
        !entry || typeof entry.username !== 'string' ||
        !Number.isSafeInteger(entry.time_centiseconds) || entry.time_centiseconds < 0
      )) {
        throw new Error('The daily leaderboard response is invalid.');
      }

      if (result.entries.length === 0) {
        showLeaderboardMessage('No daily times yet.');
        return;
      }

      $dailyLeaderboardEntries.empty();
      result.entries.forEach(entry => {
        const $row = $('<tr>');
        const $time = $('<time>', {
          datetime: `PT${(entry.time_centiseconds / 100).toFixed(2)}S`
        });
        window.walrdloTime.render($time, entry.time_centiseconds);
        $row.append(
          $('<td>').append($time),
          $('<td>', { text: entry.username })
        );
        $dailyLeaderboardEntries.append($row);
      });
    } catch (error) {
      console.error('WALRDLO daily leaderboard request failed:', error);
      showLeaderboardMessage('Unable to load the daily leaderboard.');
    }
  }

  function updateTimer() {
    const elapsedCentiseconds = Math.max(0, Math.floor((performance.now() - startedAt) / 10));
    window.walrdloTime.render($timer, elapsedCentiseconds);
    timer.dateTime = `PT${(elapsedCentiseconds / 100).toFixed(2)}S`;
  }

  async function notifyBackendStarted() {
    try {
      const response = await $.ajax({
        url: `${config.api.baseUrl}${config.api.startEndpoint}`,
        method: 'POST',
        contentType: 'application/json',
        headers: { Accept: 'application/json' },
        data: JSON.stringify({ mode, seed: $seedLabel.text().replace(/^Seed : /, '') })
      });

      return response;
    } catch (error) {
      showStatus('Game started locally; server notification is unavailable.');
      console.error('WALRDLO game start notification failed:', error);
    }
  }

  function startGame() {
    if (game.dataset.state !== 'ready' || startButton.disabled) return;

    clearHintZone();
    usedHelp = false;
    $game.attr('data-state', 'active');
    $startButton.prop('hidden', true);
    startedAt = performance.now();
    updateTimer();
    timerIntervalId = window.setInterval(updateTimer, 10);
    viewport.focus({ preventScroll: true });
    void notifyBackendStarted();
  }

  function winGame() {
    if (game.dataset.state === 'won') return;
    $game.attr('data-state', 'won');
    clearHintZone();
    dragging = false;
    $viewport.removeClass('is-panning is-person-hover is-negative-hit');
    if (timerIntervalId !== null) {
      window.clearInterval(timerIntervalId);
      timerIntervalId = null;
    }
    const elapsedCentiseconds = Math.max(0, Math.floor((performance.now() - startedAt) / 10));
    window.walrdloTime.render($timer, elapsedCentiseconds);
    timer.dateTime = `PT${(elapsedCentiseconds / 100).toFixed(2)}S`;
    const isDailyMode = mode === 'daily';
    $winText.prop('hidden', isDailyMode);
    $dailyLeaderboard.prop('hidden', !isDailyMode);
    $winNext.prop('hidden', isDailyMode);
    $winWidget.attr(
      'aria-labelledby',
      isDailyMode ? 'walrdlo-daily-leaderboard-title' : 'walrdlo-win-title'
    );
    if ($winTime.length) {
      window.walrdloTime.render($winTime, elapsedCentiseconds);
      winTime.dateTime = timer.dateTime;
    }
    if ($winNext.length && (mode === 'infinite' || mode === 'endless')) {
      $winNext.text('Next Level');
      $winNext.attr('href', './game.html?mode=infinite');
    } else if ($winNext.length && mode === 'story' && levelParam) {
      const currentLevel = Number(levelParam);
      if (Number.isFinite(currentLevel) && currentLevel < 10) {
        $winNext.text('Next Level');
        $winNext.attr('href', `./game.html?level=${currentLevel + 1}`);
      } else {
        $winNext.text('Level Selector');
        $winNext.attr('href', './level-selector.html');
      }
    }
    if ($winWidget.length) {
      $winWidget.prop('hidden', false);
    }
    showStatus('Found g1! You win.');

    if (window.walrdloApi && !usedHelp) {
      const elapsedSeconds = Math.floor(elapsedCentiseconds / 100);
      const payload = {
        mode,
        elapsed_seconds: elapsedSeconds,
        elapsed_centiseconds: elapsedCentiseconds,
        seed: $seedLabel.text().replace(/^Seed : /, '')
      };
      if (mode === 'story' && levelParam) {
        payload.level_id = Number(levelParam);
      }
      window.walrdloApi.completeGame(payload)
        .then(result => {
          if (!result || !Number.isSafeInteger(result.total_coins) || result.total_coins < 0) {
            throw new Error('The game completion response contained an invalid coin balance.');
          }
          const balanceElement = document.getElementById('walrdlo-wallet-balance');
          if (balanceElement) balanceElement.textContent = String(result.total_coins);
        })
        .catch(error => {
          if (error.status !== 401) {
            console.error('WALRDLO completion sync failed:', error);
          }
        })
        .finally(() => {
          if (isDailyMode) void loadDailyLeaderboard();
        });
    } else if (isDailyMode) {
      void loadDailyLeaderboard();
    }
  }

  function triggerNegativeFeedback() {
    $viewport.addClass('is-negative-hit');
    if (negativeFeedbackTimeoutId !== null) {
      window.clearTimeout(negativeFeedbackTimeoutId);
    }
    negativeFeedbackTimeoutId = window.setTimeout(() => {
      $viewport.removeClass('is-negative-hit');
      negativeFeedbackTimeoutId = null;
    }, 450);
  }

  function buildCapsuleColliders(people) {
    if (!Array.isArray(people)) return [];
    return people
      .filter(p => p && p.bounds && typeof p.bounds.x === 'number')
      .map(p => {
        const { x: bx, y: by, width: bw, height: bh } = p.bounds;
        const r = Math.max(4, bw * 0.5);
        const cx = bx + bw * 0.5;
        const y1 = by + r;
        const y2 = Math.max(y1, by + bh - r);
        return {
          id: p.id,
          character: p.character,
          event: p.event === 'positive' || p.character === 'g1' ? 'positive' : 'negative',
          cx,
          y1,
          y2,
          rSq: r * r
        };
      });
  }

  function hitTestPerson(clientX, clientY) {
    if (!peopleColliders.length || !scale) return null;
    const rect = viewport.getBoundingClientRect();
    const imgX = (clientX - rect.left - x) / scale;
    const imgY = (clientY - rect.top - y) / scale;

    for (let i = peopleColliders.length - 1; i >= 0; i--) {
      const c = peopleColliders[i];
      const clampedY = Math.max(c.y1, Math.min(c.y2, imgY));
      const dx = imgX - c.cx;
      const dy = imgY - clampedY;
      if (dx * dx + dy * dy <= c.rSq) {
        return c;
      }
    }
    return null;
  }

  function applySceneData(data) {
    const imageUrl = typeof data.image_url === 'string' ? data.image_url : '';
    const seed = typeof data.seed === 'string' || typeof data.seed === 'number'
      ? String(data.seed)
      : '';
    const colliders = Array.isArray(data.people) ? buildCapsuleColliders(data.people) : [];
    if (!imageUrl || !seed || !colliders.some(person => person.event === 'positive')) {
      throw new Error('The scene response is missing its image, seed, or target.');
    }

    if (typeof data.mode === 'string' && data.mode) mode = data.mode;
    if ($helpButton.length && (levelParam || sourceParam === 'story' || mode === 'story')) {
      $helpButton.prop('hidden', true);
    }
    updateSceneName();
    if (typeof data.title === 'string' && data.title) {
      $sceneTitle.text(data.title);
      document.title = `${data.title} | WALRDLO`;
    }
    readyMessage = '';
    sceneSeed = seed;
    peopleColliders = colliders;
    sceneReady = true;
    imageReady = false;
    $image.attr('src', imageUrl);
  }

  async function loadLocalSceneData() {
    const peopleUrl = levelParam
      ? `${config.assets.levelsDir}/${encodeURIComponent(levelParam)}.json`
      : config.assets.peopleJson;
    const imageUrl = levelParam
      ? `${config.assets.levelsDir}/${encodeURIComponent(levelParam)}.png`
      : config.assets.placeholderImage;

    try {
      const data = await $.ajax({
        url: peopleUrl,
        method: 'GET',
        dataType: 'json',
        headers: { Accept: 'application/json' }
      });

      const seed = typeof data.seed === 'string' || typeof data.seed === 'number'
        ? String(data.seed)
        : '';
      const colliders = Array.isArray(data.people) ? buildCapsuleColliders(data.people) : [];
      if (!seed || !colliders.some(person => person.event === 'positive')) {
        throw new Error('The local scene is missing its seed or target.');
      }

      readyMessage = 'Offline scene loaded from local assets.';
      sceneSeed = seed;
      peopleColliders = colliders;
      sceneReady = true;
      imageReady = false;
      $image.attr('src', imageUrl);
    } catch (error) {
      console.error(`WALRDLO local scene data failed (${peopleUrl}):`, error);
      showStatus('Unable to load the level.');
    }
  }

  async function loadSceneData() {
    try {
      const params = new URLSearchParams({ mode });
      if (levelParam) params.set('level', levelParam);
      const url = `${config.api.baseUrl}${config.api.sceneEndpoint}?${params.toString()}`;
      const data = await $.ajax({
        url,
        method: 'GET',
        dataType: 'json',
        headers: { Accept: 'application/json' }
      });

      if (!data || typeof data !== 'object') {
        throw new Error('Scene response must be a JSON object.');
      }
      applySceneData(data);
    } catch (error) {
      console.error('WALRDLO scene data request failed:', error);
      if (mode === 'story') {
        await loadLocalSceneData();
      } else {
        showStatus('Unable to load the level.');
      }
    }
  }

  $image.on('load', () => {
    imageReady = true;
    fitMap();
    updateReadiness();
  });
  $image.on('error', () => {
    setLoading();
    showStatus('Unable to load the level image.');
  });

  $startButton.on('click', startGame);
  window.walrdloFocusHintZone = focusHintZone;
  window.addEventListener('walrdlo:help-used', () => {
    if (game.dataset.state !== 'active' || startedAt === null) return;
    usedHelp = true;
    startedAt -= 60_000;
    updateTimer();
    focusHintZone();
  });

  viewport.addEventListener('wheel', event => {
    if (game.dataset.state !== 'active') return;
    event.preventDefault();
    zoomAt(event.clientX, event.clientY, event.deltaY < 0 ? 1.1 : 1 / 1.1);
  }, { passive: false });

  $viewport.on('pointerdown', e => {
    const event = e.originalEvent;
    if (game.dataset.state !== 'active' || event.button !== 0) return;

    dragging = true;
    pointerMoved = false;
    pointerDownX = event.clientX;
    pointerDownY = event.clientY;
    pointerX = event.clientX;
    pointerY = event.clientY;
    $viewport.addClass('is-panning');
    viewport.setPointerCapture(event.pointerId);
  });

  $viewport.on('pointermove', e => {
    const event = e.originalEvent;
    if (game.dataset.state !== 'active') return;

    if (!dragging) {
      const hit = hitTestPerson(event.clientX, event.clientY);
      $viewport.toggleClass('is-person-hover', Boolean(hit));
      return;
    }

    if (!pointerMoved && Math.hypot(event.clientX - pointerDownX, event.clientY - pointerDownY) > DRAG_THRESHOLD_PX) {
      pointerMoved = true;
    }

    x += event.clientX - pointerX;
    y += event.clientY - pointerY;
    pointerX = event.clientX;
    pointerY = event.clientY;
    renderMap();
  });

  function stopDragging(e) {
    const event = e && e.originalEvent ? e.originalEvent : e;
    if (!dragging) return;
    const wasClick = !pointerMoved && event && event.type === 'pointerup' && game.dataset.state === 'active';
    dragging = false;
    $viewport.removeClass('is-panning');

    if (wasClick) {
      const hit = hitTestPerson(event.clientX, event.clientY);
      if (hit) {
        if (hit.event === 'positive') {
          winGame();
        } else {
          triggerNegativeFeedback();
        }
      }
    }
  }

  $viewport.on('pointerup', stopDragging);
  $viewport.on('pointercancel', stopDragging);

  $viewport.on('keydown', event => {
    if (game.dataset.state !== 'active') return;

    const panDistance = 40;
    switch (event.key) {
      case 'ArrowLeft':
        x += panDistance;
        break;
      case 'ArrowRight':
        x -= panDistance;
        break;
      case 'ArrowUp':
        y += panDistance;
        break;
      case 'ArrowDown':
        y -= panDistance;
        break;
      case '+':
      case '=':
        zoomAtCenter(1.2);
        return;
      case '-':
        zoomAtCenter(1 / 1.2);
        return;
      case 'Home':
        fitMap();
        return;
      default:
        return;
    }

    event.preventDefault();
    renderMap();
  });

  $(window).on('resize', fitMap);
  setLoading();
  void loadSceneData();
})();