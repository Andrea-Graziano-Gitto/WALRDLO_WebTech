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
      logo: '../img/logo.svg'
    },
    fallbackSeed: '02-12-26'
  };

  const game = document.getElementById('walrdlo-game');
  if (!game) return;

  const viewport = document.getElementById('walrdlo-game-viewport');
  const content = document.getElementById('walrdlo-game-content');
  const image = document.getElementById('walrdlo-game-map');
  const startButton = document.getElementById('walrdlo-game-start');
  const timer = document.getElementById('walrdlo-game-timer');
  const seedLabel = document.getElementById('walrdlo-game-seed');
  const sceneTitle = document.getElementById('walrdlo-game-title');
  const status = document.getElementById('walrdlo-game-status');
  const logoImage = document.querySelector('.walrdlo-game-brand img');

  if (!viewport || !content || !image || !startButton || !timer || !seedLabel || !sceneTitle || !status) return;

  let mode = new URLSearchParams(window.location.search).get('mode') || 'daily';
  let startedAt = null;
  let scale = 1;
  let x = 0;
  let y = 0;
  let dragging = false;
  let pointerX = 0;
  let pointerY = 0;
  let usingFallbackImage = true;

  document.querySelectorAll('.walrdlo-game-brand, .walrdlo-game-action--home').forEach(link => {
    link.href = config.routes.home;
  });
  if (logoImage) logoImage.src = config.assets.logo;
  image.src = config.assets.placeholderImage;
  seedLabel.textContent = `Seed : ${config.fallbackSeed}`;

  function showStatus(message) {
    status.textContent = message;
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
    if (game.dataset.state === 'active') return;

    game.dataset.state = 'active';
    startButton.hidden = true;
    startedAt = Date.now();
    updateTimer();
    window.setInterval(updateTimer, 1000);
    viewport.focus({ preventScroll: true });
    void notifyBackendStarted();
  }

  function applySceneData(data) {
    if (typeof data.mode === 'string' && data.mode) mode = data.mode;
    if (typeof data.seed === 'string' || typeof data.seed === 'number') {
      seedLabel.textContent = `Seed : ${data.seed}`;
    }
    if (typeof data.title === 'string' && data.title) {
      sceneTitle.textContent = data.title;
      document.title = `${data.title} | WALRDLO`;
    }
    if (typeof data.image_url === 'string' && data.image_url) {
      usingFallbackImage = false;
      image.src = data.image_url;
    }
  }

  async function loadSceneData() {
    try {
      const separator = config.api.sceneEndpoint.includes('?') ? '&' : '?';
      const url = `${config.api.baseUrl}${config.api.sceneEndpoint}${separator}mode=${encodeURIComponent(mode)}`;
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
      showStatus('Offline scene loaded from the local placeholder.');
      console.error('WALRDLO scene data request failed:', error);
    }
  }

  image.addEventListener('load', fitMap);
  image.addEventListener('error', () => {
    if (!usingFallbackImage) {
      usingFallbackImage = true;
      image.src = config.assets.placeholderImage;
      showStatus('The scene image could not be loaded; using the local map.');
      return;
    }
    showStatus('The local map image could not be loaded.');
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
    pointerX = event.clientX;
    pointerY = event.clientY;
    viewport.classList.add('is-panning');
    viewport.setPointerCapture(event.pointerId);
  });

  viewport.addEventListener('pointermove', event => {
    if (!dragging) return;

    x += event.clientX - pointerX;
    y += event.clientY - pointerY;
    pointerX = event.clientX;
    pointerY = event.clientY;
    renderMap();
  });

  function stopDragging() {
    dragging = false;
    viewport.classList.remove('is-panning');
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
  if (image.complete) fitMap();
  void loadSceneData();
})();
