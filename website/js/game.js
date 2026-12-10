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

  const game = document.getElementById('walrdlo-game');
  if (!game) return;

  const viewport = document.getElementById('walrdlo-game-viewport');
  const content = document.getElementById('walrdlo-game-content');
  const image = document.getElementById('walrdlo-game-map');
  const startButton = document.getElementById('walrdlo-game-start');
  const startLabel = startButton && startButton.querySelector('span');
  const timer = document.getElementById('walrdlo-game-timer');
  const seedLabel = document.getElementById('walrdlo-game-seed');
  const sceneTitle = document.getElementById('walrdlo-game-title');
  const sceneName = document.getElementById('walrdlo-scene-name');
  const status = document.getElementById('walrdlo-game-status');
  const logoImage = document.querySelector('.walrdlo-game-brand img');
  const winWidget = document.getElementById('walrdlo-win-widget');
  const winTime = document.getElementById('walrdlo-win-time');
  const winNext = document.getElementById('walrdlo-win-next');
  const negativeFeedback = document.getElementById('walrdlo-negative-feedback');

  if (!viewport || !content || !image || !startButton || !startLabel || !timer || !seedLabel || !sceneTitle || !status) return;

  const urlParams = new URLSearchParams(window.location.search);
  const levelParam = urlParams.get('level');
  let mode = urlParams.get('mode') || (levelParam ? 'story' : 'daily');
  let startedAt = null;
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

  function updateSceneName() {
    if (!sceneName) return;
    const name = levelParam
      ? `Level ${levelParam}`
      : mode === 'infinite' || mode === 'endless'
        ? 'Endless'
        : 'Daily';
    sceneName.textContent = name;
    if (!levelParam) sceneTitle.textContent = `WALRDLO ${name} game`;
  }

  updateSceneName();

  document.querySelectorAll('.walrdlo-game-brand, .walrdlo-game-action--home').forEach(link => {
    link.href = config.routes.home;
  });
  if (logoImage) logoImage.src = config.assets.logo;
  if (levelParam) {
    sceneTitle.textContent = `WALRDLO Level ${levelParam}`;
    document.title = `WALRDLO — Level ${levelParam}`;
  }

  function showStatus(message) {
    status.textContent = message;
  }

  function setLoading() {
    game.dataset.state = 'loading';
    startButton.disabled = true;
    startLabel.textContent = 'Level loading';
    seedLabel.textContent = '';
    sceneReady = false;
    imageReady = false;
    sceneSeed = '';
    peopleColliders = [];
  }

  function updateReadiness() {
    const hasTarget = peopleColliders.some(person => person.event === 'positive');
    if (!sceneReady || !imageReady || !hasTarget || !sceneSeed) return;

    game.dataset.state = 'ready';
    startButton.disabled = false;
    startLabel.textContent = 'Tap to start the time';
    seedLabel.textContent = `Seed : ${sceneSeed}`;
    showStatus(readyMessage);
  }

  function renderMap() {
    content.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
  }

  function fitMap() {
    if (!image.naturalWidth || !image.naturalHeight || !viewport.clientWidth || !viewport.clientHeight) return;

    const width = viewport.clientWidth;
    const height = viewport.clientHeight;
    content.style.width = `${image.naturalWidth}px`;
    content.style.height = `${image.naturalHeight}px`;
    scale = Math.min(width / image.naturalWidth, height / image.naturalHeight);
    x = (width - image.naturalWidth * scale) / 2;
    y = (height - image.naturalHeight * scale) / 2;
    renderMap();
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

  function formatElapsed(seconds) {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const remainingSeconds = seconds % 60;
    return [hours, minutes, remainingSeconds].map(value => String(value).padStart(2, '0')).join(':');
  }

  function updateTimer() {
    const elapsed = Math.floor((Date.now() - startedAt) / 1000);
    timer.textContent = formatElapsed(elapsed);
    timer.dateTime = `PT${elapsed}S`;
  }

  async function notifyBackendStarted() {
    try {
      const response = await fetch(`${config.api.baseUrl}${config.api.startEndpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ mode, seed: seedLabel.textContent.replace(/^Seed : /, '') })
      });

      if (!response.ok) {
        throw new Error(`Start notification failed (${response.status}).`);
      }

      await response.json();
    } catch (error) {
      showStatus('Game started locally; server notification is unavailable.');
      console.error('WALRDLO game start notification failed:', error);
    }
  }

  function startGame() {
    if (game.dataset.state !== 'ready' || startButton.disabled) return;

    game.dataset.state = 'active';
    startButton.hidden = true;
    startedAt = Date.now();
    updateTimer();
    timerIntervalId = window.setInterval(updateTimer, 1000);
    viewport.focus({ preventScroll: true });
    void notifyBackendStarted();
  }

  function winGame() {
    if (game.dataset.state === 'won') return;
    game.dataset.state = 'won';
    dragging = false;
    viewport.classList.remove('is-panning', 'is-person-hover', 'is-negative-hit');
    if (timerIntervalId !== null) {
      window.clearInterval(timerIntervalId);
      timerIntervalId = null;
    }
    updateTimer();
    if (winTime) {
      winTime.textContent = timer.textContent;
      winTime.dateTime = timer.dateTime;
    }
    if (winNext && (mode === 'infinite' || mode === 'endless')) {
      winNext.textContent = 'Next Level';
      winNext.href = './game.html?mode=infinite';
    } else if (winNext && mode === 'daily') {
      winNext.textContent = 'Leaderboard';
      winNext.href = './leaderboard.html';
    } else if (winNext && mode === 'story' && levelParam) {
      const currentLevel = Number(levelParam);
      if (Number.isFinite(currentLevel) && currentLevel < 10) {
        winNext.textContent = 'Next Level';
        winNext.href = `./game.html?level=${currentLevel + 1}`;
      } else {
        winNext.textContent = 'Level Selector';
        winNext.href = './level-selector.html';
      }
    }
    if (winWidget) {
      winWidget.hidden = false;
    }
    showStatus('Found g1! You win.');

    if (window.walrdloApi) {
      const elapsedSeconds = startedAt ? Math.max(0, Math.floor((Date.now() - startedAt) / 1000)) : 0;
      const payload = {
        mode,
        elapsed_seconds: elapsedSeconds,
        seed: seedLabel.textContent.replace(/^Seed : /, '')
      };
      if (mode === 'story' && levelParam) {
        payload.level_id = Number(levelParam);
      }
      window.walrdloApi.completeGame(payload).catch(error => {
        if (error.status !== 401) {
          console.error('WALRDLO completion sync failed:', error);
        }
      });
    }
  }

  function triggerNegativeFeedback() {
    viewport.classList.add('is-negative-hit');
    if (negativeFeedbackTimeoutId !== null) {
      window.clearTimeout(negativeFeedbackTimeoutId);
    }
    negativeFeedbackTimeoutId = window.setTimeout(() => {
      viewport.classList.remove('is-negative-hit');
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
    updateSceneName();
    if (typeof data.title === 'string' && data.title) {
      sceneTitle.textContent = data.title;
      document.title = `${data.title} | WALRDLO`;
    }
    readyMessage = '';
    sceneSeed = seed;
    peopleColliders = colliders;
    sceneReady = true;
    imageReady = false;
    image.src = imageUrl;
  }

  async function loadLocalSceneData() {
    const peopleUrl = levelParam
      ? `${config.assets.levelsDir}/${encodeURIComponent(levelParam)}.json`
      : config.assets.peopleJson;
    const imageUrl = levelParam
      ? `${config.assets.levelsDir}/${encodeURIComponent(levelParam)}.png`
      : config.assets.placeholderImage;

    try {
      const response = await fetch(peopleUrl, { headers: { Accept: 'application/json' } });
      if (!response.ok) {
        throw new Error(`Local scene request failed (${response.status}).`);
      }

      const data = await response.json();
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
      image.src = imageUrl;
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
      const response = await fetch(url, { headers: { Accept: 'application/json' } });

      if (!response.ok) {
        throw new Error(`Scene request failed (${response.status}).`);
      }

      const data = await response.json();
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

  image.addEventListener('load', () => {
    imageReady = true;
    fitMap();
    updateReadiness();
  });
  image.addEventListener('error', () => {
    setLoading();
    showStatus('Unable to load the level image.');
  });

  startButton.addEventListener('click', startGame);

  viewport.addEventListener('wheel', event => {
    if (game.dataset.state !== 'active') return;
    event.preventDefault();
    zoomAt(event.clientX, event.clientY, event.deltaY < 0 ? 1.1 : 1 / 1.1);
  }, { passive: false });

  viewport.addEventListener('pointerdown', event => {
    if (game.dataset.state !== 'active' || event.button !== 0) return;

    dragging = true;
    pointerMoved = false;
    pointerDownX = event.clientX;
    pointerDownY = event.clientY;
    pointerX = event.clientX;
    pointerY = event.clientY;
    viewport.classList.add('is-panning');
    viewport.setPointerCapture(event.pointerId);
  });

  viewport.addEventListener('pointermove', event => {
    if (game.dataset.state !== 'active') return;

    if (!dragging) {
      const hit = hitTestPerson(event.clientX, event.clientY);
      viewport.classList.toggle('is-person-hover', Boolean(hit));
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

  function stopDragging(event) {
    if (!dragging) return;
    const wasClick = !pointerMoved && event && event.type === 'pointerup' && game.dataset.state === 'active';
    dragging = false;
    viewport.classList.remove('is-panning');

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

  viewport.addEventListener('pointerup', stopDragging);
  viewport.addEventListener('pointercancel', stopDragging);

  viewport.addEventListener('keydown', event => {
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

  window.addEventListener('resize', fitMap);
  setLoading();
  void loadSceneData();
})();
