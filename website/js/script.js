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
    const $dateElement = $('#walrdlo-date');
    const $modeGroup = $('.walrdlo-modes');
    const $status = $('#walrdlo-status');

    if (!$dateElement.length || !$modeGroup.length || !$status.length) return;

    const today = new Date();
    $dateElement.attr('datetime', today.toISOString().slice(0, 10));
    $dateElement.text(new Intl.DateTimeFormat(config.date.locale, config.date.options).format(today));

    const $modeButtons = $modeGroup.find('[data-mode]');

    function showStatus(message) {
      $status.text(message);
      $status.prop('hidden', !message);
    }

    function navigateToMode(mode) {
      const route = config.routes[mode];
      if (route) {
        $(window).attr('location', route);
        return true;
      }
      return false;
    }

    $modeGroup.on('click', async event => {
      const $button = $(event.target).closest('[data-mode]');
      if (!$button.length || !$modeGroup.has($button[0]).length) return;

      const mode = $button.attr('data-mode');
      const endpoint = config.api.endpoints[mode];
      if (!endpoint) return;

      $modeButtons.each((_, modeButton) => {
        $(modeButton).prop('disabled', true);
      });
      $modeGroup.attr('aria-busy', 'true');
      showStatus(`Opening ${mode} mode...`);

      try {
        const response = await $.ajax({
          url: `${config.api.baseUrl}${endpoint}`,
          method: 'POST',
          contentType: 'application/json',
          dataType: 'json',
          headers: { Accept: 'application/json' },
          data: JSON.stringify({ mode })
        });

        const result = response;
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
        $modeButtons.each((_, modeButton) => {
          $(modeButton).prop('disabled', false);
        });
        $modeGroup.removeAttr('aria-busy');
      }
    });
  }

  function initializeAuthentication() {
    const $page = $('#walrdlo-page');
    const $overlay = $('#walrdlo-auth-overlay');
    const $form = $('#walrdlo-auth-form');
    const $usernameInput = $('#walrdlo-auth-username');
    const $passwordInput = $('#walrdlo-auth-password');
    const $message = $('#walrdlo-auth-message');
    const $usernameLabel = $('#walrdlo-username');
    const $pageStatus = $('#walrdlo-status');
    const $modeGroup = $('.walrdlo-modes');
    const $accountFooter = $('.walrdlo-account-footer');
    const $logoutButton = $('#walrdlo-logout');
    const $deleteAccountButton = $('#walrdlo-delete-account');

    if (!$page.length || !$overlay.length || !$form.length || !$usernameInput.length || !$passwordInput.length || !$message.length ||
        !$usernameLabel.length || !$pageStatus.length || !$modeGroup.length || !$accountFooter.length ||
        !$logoutButton.length || !$deleteAccountButton.length) return;

    const $submitButton = $form.find('button[type="submit"]');
    if (!$submitButton.length) return;

    function showPage(user) {
      $usernameLabel.text(`, ${user.username}`);
      $page.prop('inert', false);
      $page.removeAttr('aria-hidden');
      $modeGroup.prop('inert', false).removeAttr('aria-hidden');
      $accountFooter.prop('inert', false).removeAttr('aria-hidden');
      $overlay.prop('hidden', true);
      $pageStatus.prop('hidden', true);
      $pageStatus.text('');
    }

    function showLogin() {
      $usernameLabel.text(' QUI');
      $page.prop('inert', true);
      $page.attr('aria-hidden', 'true');
      $modeGroup.prop('inert', true).attr('aria-hidden', 'true');
      $accountFooter.prop('inert', true).attr('aria-hidden', 'true');
      $overlay.prop('hidden', false);
      $usernameInput.trigger('focus');
    }

    function showMessage(text) {
      $message.text(text);
    }

    $.Deferred(dfd => {
      window.walrdloApi.getMe().then(dfd.resolve, dfd.reject);
    })
      .done(({ user }) => {
        if (user) {
          showPage(user);
          return;
        }
        showLogin();
      })
      .fail(error => {
        showLogin();
        showMessage('Unable to verify your account. Please log in.');
        console.error('WALRDLO account check failed:', error);
      });

    $form.on('submit', async event => {
      event.preventDefault();
      showMessage('');
      $submitButton.prop('disabled', true);

      try {
        const { user } = await window.walrdloApi.login($.trim(String($usernameInput.val())), String($passwordInput.val()));
        showPage(user);
      } catch (error) {
        showMessage(error.message);
      } finally {
        $submitButton.prop('disabled', false);
      }
    });

    $logoutButton.on('click', async () => {
      $logoutButton.prop('disabled', true);
      try {
        await window.walrdloApi.logout();
        $passwordInput.val('');
        showLogin();
        showMessage('');
      } catch (error) {
        $pageStatus.text(`Logout failed: ${error.message}`);
        $pageStatus.prop('hidden', false);
        console.error('WALRDLO logout failed:', error);
      } finally {
        $logoutButton.prop('disabled', false);
      }
    });

    $deleteAccountButton.on('click', async () => {
      const confirmed = $(window)[0].confirm('Delete your account and all saved progress? This cannot be undone.');
      if (!confirmed) return;

      $deleteAccountButton.prop('disabled', true);
      try {
        await window.walrdloApi.deleteAccount();
        $usernameInput.val('');
        $passwordInput.val('');
        showLogin();
        showMessage('Account deleted. You can create a new account now.');
      } catch (error) {
        $pageStatus.text(`Account deletion failed: ${error.message}`);
        $pageStatus.prop('hidden', false);
        console.error('WALRDLO account deletion failed:', error);
      } finally {
        $deleteAccountButton.prop('disabled', false);
      }
    });
  }

  function initializeMapWorkspace() {
    const $viewport = $('#zoomViewport');
    const $content = $('#zoomContent');
    const $image = $('#zoomImage');
    const $label = $('#zoomLabel');
    const $zoomIn = $('#zoomIn');
    const $zoomOut = $('#zoomOut');
    const $reset = $('#reset');

    if (!$viewport.length || !$content.length || !$image.length || !$label.length || !$zoomIn.length || !$zoomOut.length || !$reset.length) return;

    let scale = 1;
    let x = 0;
    let y = 0;
    let dragging = false;
    let pointerX = 0;
    let pointerY = 0;

    const MIN_SCALE = 0.1;
    const MAX_SCALE = 4;

    function render() {
      $content.css('transform', `translate(${x}px, ${y}px) scale(${scale})`);
      $label.text(`${Math.round(scale * 100)}%`);
    }

    function fitToViewport() {
      const naturalWidth = $image.prop('naturalWidth');
      const naturalHeight = $image.prop('naturalHeight');
      if (!naturalWidth || !naturalHeight) return;

      const width = $viewport.innerWidth();
      const height = $viewport.innerHeight();
      if (!width || !height) return;

      $content.css({
        width: `${naturalWidth}px`,
        height: `${naturalHeight}px`
      });
      scale = Math.min(width / naturalWidth, height / naturalHeight);
      x = (width - naturalWidth * scale) / 2;
      y = (height - naturalHeight * scale) / 2;
      render();
    }

    function zoomAt(clientX, clientY, factor) {
      const rect = $viewport[0].getBoundingClientRect();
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
      const rect = $viewport[0].getBoundingClientRect();
      zoomAt(rect.left + rect.width / 2, rect.top + rect.height / 2, factor);
    }

    function stopDragging() {
      dragging = false;
      $viewport.removeClass('dragging');
    }

    if ($image.prop('complete')) {
      fitToViewport();
    } else {
      $image.one('load', fitToViewport);
    }

    $viewport.on('wheel', event => {
      event.preventDefault();
      const originalEvent = event.originalEvent;
      zoomAt(originalEvent.clientX, originalEvent.clientY, originalEvent.deltaY < 0 ? 1.1 : 1 / 1.1);
    });

    $viewport.on('pointerdown', event => {
      const originalEvent = event.originalEvent;
      if (originalEvent.button !== 0) return;

      dragging = true;
      pointerX = originalEvent.clientX;
      pointerY = originalEvent.clientY;
      $viewport.addClass('dragging');
      $viewport[0].setPointerCapture(originalEvent.pointerId);
    });

    $viewport.on('pointermove', event => {
      if (!dragging) return;

      const originalEvent = event.originalEvent;
      x += originalEvent.clientX - pointerX;
      y += originalEvent.clientY - pointerY;
      pointerX = originalEvent.clientX;
      pointerY = originalEvent.clientY;
      render();
    });

    $viewport.on('pointerup', stopDragging);
    $viewport.on('pointercancel', stopDragging);

    $viewport.on('keydown', event => {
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

    $zoomIn.on('click', () => zoomAtCenter(1.2));
    $zoomOut.on('click', () => zoomAtCenter(1 / 1.2));
    $reset.on('click', fitToViewport);
    $(window).on('resize', fitToViewport);
  }

  $(() => {
    initializeLandingPage();
    initializeAuthentication();
    initializeMapWorkspace();
  });
})();