(() => {
  const config = {
    // Set a route here to use it when the API is unavailable or after a successful response.
    routes: {
      daily: null,
      infinite: null,
      story: null
    },
    // Flask can expose these JSON routes; each handler can read/write game state with SQLite.
    api: {
      baseUrl: '',
      endpoints: {
        daily: '/api/mode/daily',
        infinite: '/api/mode/infinite',
        story: '/api/mode/story'
      }
    },
    date: {
      locale: 'en-US',
      options: { year: 'numeric', month: 'long', day: 'numeric' }
    }
  };

  function initializeLandingPage() {
    const dateElement = document.getElementById('walrdlo-date');
    const modeGroup = document.querySelector('.walrdlo-modes');
    const status = document.getElementById('walrdlo-status');

    if (!dateElement || !modeGroup || !status) return;

    const today = new Date();
    dateElement.dateTime = today.toISOString().slice(0, 10);
    dateElement.textContent = new Intl.DateTimeFormat(config.date.locale, config.date.options).format(today);

    const modeButtons = Array.from(modeGroup.querySelectorAll('[data-mode]'));

    function showStatus(message) {
      status.textContent = message;
      status.hidden = !message;
    }

    function navigateToMode(mode) {
      const route = config.routes[mode];
      if (route) {
        window.location.assign(route);
        return true;
      }
      return false;
    }

    modeGroup.addEventListener('click', async event => {
      const button = event.target.closest('[data-mode]');
      if (!button || !modeGroup.contains(button)) return;

      const mode = button.dataset.mode;
      const endpoint = config.api.endpoints[mode];
      if (!endpoint) return;

      modeButtons.forEach(modeButton => {
        modeButton.disabled = true;
      });
      modeGroup.setAttribute('aria-busy', 'true');
      showStatus(`Opening ${mode} mode...`);

      try {
        const response = await fetch(`${config.api.baseUrl}${endpoint}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify({ mode })
        });

        if (!response.ok) {
          throw new Error(`Mode request failed (${response.status}).`);
        }

        const result = await response.json();
        if (typeof result.message === 'string') {
          showStatus(result.message);
        } else {
          showStatus(`${mode[0].toUpperCase()}${mode.slice(1)} mode is ready.`);
        }

        navigateToMode(mode);
      } catch (error) {
        if (!navigateToMode(mode)) {
          showStatus(`${mode[0].toUpperCase()}${mode.slice(1)} mode is unavailable right now.`);
        }
        console.error('WALRDLO mode request failed:', error);
      } finally {
        modeButtons.forEach(modeButton => {
          modeButton.disabled = false;
        });
        modeGroup.removeAttribute('aria-busy');
      }
    });
  }

  function initializeMapWorkspace() {
    const viewport = document.getElementById('zoomViewport');
    const content = document.getElementById('zoomContent');
    const image = document.getElementById('zoomImage');
    const label = document.getElementById('zoomLabel');
    const zoomIn = document.getElementById('zoomIn');
    const zoomOut = document.getElementById('zoomOut');
    const reset = document.getElementById('reset');

    if (!viewport || !content || !image || !label || !zoomIn || !zoomOut || !reset) return;

    let scale = 1;
    let x = 0;
    let y = 0;
    let dragging = false;
    let pointerX = 0;
    let pointerY = 0;

    const MIN_SCALE = 0.1;
    const MAX_SCALE = 4;

    function render() {
      content.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
      label.textContent = `${Math.round(scale * 100)}%`;
    }

    function fitToViewport() {
      if (!image.naturalWidth || !image.naturalHeight) return;

      const width = viewport.clientWidth;
      const height = viewport.clientHeight;
      if (!width || !height) return;

      content.style.width = `${image.naturalWidth}px`;
      content.style.height = `${image.naturalHeight}px`;
      scale = Math.min(width / image.naturalWidth, height / image.naturalHeight);
      x = (width - image.naturalWidth * scale) / 2;
      y = (height - image.naturalHeight * scale) / 2;
      render();
    }

    function zoomAt(clientX, clientY, factor) {
      const rect = viewport.getBoundingClientRect();
      const pointX = clientX - rect.left;
      const pointY = clientY - rect.top;
      const nextScale = Math.max(MIN_SCALE, Math.min(MAX_SCALE, scale * factor));
      const ratio = nextScale / scale;

      x = pointX - (pointX - x) * ratio;
      y = pointY - (pointY - y) * ratio;
      scale = nextScale;
      render();
    }

    function zoomAtCenter(factor) {
      const rect = viewport.getBoundingClientRect();
      zoomAt(rect.left + rect.width / 2, rect.top + rect.height / 2, factor);
    }

    function stopDragging() {
      dragging = false;
      viewport.classList.remove('dragging');
    }

    if (image.complete) {
      fitToViewport();
    } else {
      image.addEventListener('load', fitToViewport, { once: true });
    }

    viewport.addEventListener('wheel', event => {
      event.preventDefault();
      zoomAt(event.clientX, event.clientY, event.deltaY < 0 ? 1.1 : 1 / 1.1);
    }, { passive: false });

    viewport.addEventListener('pointerdown', event => {
      if (event.button !== 0) return;

      dragging = true;
      pointerX = event.clientX;
      pointerY = event.clientY;
      viewport.classList.add('dragging');
      viewport.setPointerCapture(event.pointerId);
    });

    viewport.addEventListener('pointermove', event => {
      if (!dragging) return;

      x += event.clientX - pointerX;
      y += event.clientY - pointerY;
      pointerX = event.clientX;
      pointerY = event.clientY;
      render();
    });

    viewport.addEventListener('pointerup', stopDragging);
    viewport.addEventListener('pointercancel', stopDragging);

    viewport.addEventListener('keydown', event => {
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
          fitToViewport();
          return;
        default:
          return;
      }

      event.preventDefault();
      render();
    });

    zoomIn.addEventListener('click', () => zoomAtCenter(1.2));
    zoomOut.addEventListener('click', () => zoomAtCenter(1 / 1.2));
    reset.addEventListener('click', fitToViewport);
    window.addEventListener('resize', fitToViewport);
  }

  initializeLandingPage();
  initializeMapWorkspace();
})();
