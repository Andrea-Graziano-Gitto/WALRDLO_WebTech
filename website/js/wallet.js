(() => {
  const balanceElement = document.getElementById('walrdlo-wallet-balance');
  const helpButton = document.getElementById('walrdlo-help-button');
  const statusElement = document.getElementById('walrdlo-wallet-status');
  const gameElement = document.getElementById('walrdlo-game');

  if (!balanceElement || !statusElement) return;

  let authenticated = false;
  let isHelpHovered = false;
  let isHoverHelpMessage = false;

  function setStatus(message) {
    statusElement.textContent = message;
    statusElement.hidden = !message;
  }

  function setBalance(coins) {
    if (!Number.isSafeInteger(coins) || coins < 0) {
      throw new Error('The server returned an invalid coin balance.');
    }
    balanceElement.textContent = String(coins);
  }

  function updateHelpAvailability() {
    if (helpButton) {
      helpButton.disabled = !authenticated || Boolean(gameElement && gameElement.dataset.state !== 'active');
    }
  }

  async function loadWallet() {
    try {
      const { user } = await window.walrdloApi.getMe();
      if (!user) {
        balanceElement.textContent = '—';
        if (helpButton) setStatus('Log in from the home page to use help.');
        return;
      }

      setBalance(user.coins);
      authenticated = true;
      updateHelpAvailability();
      setStatus('');
    } catch (error) {
      balanceElement.textContent = '—';
      setStatus('Unable to load your coin balance.');
      console.error('WALRDLO wallet request failed:', error);
    }
  }

  if (helpButton) {
    helpButton.addEventListener('mouseenter', () => {
      isHelpHovered = true;
    });
    helpButton.addEventListener('mouseleave', () => {
      isHelpHovered = false;
      if (isHoverHelpMessage) {
        isHoverHelpMessage = false;
        setStatus('');
      }
    });

    if (gameElement) {
      new MutationObserver(updateHelpAvailability).observe(gameElement, {
        attributes: true,
        attributeFilter: ['data-state']
      });
    }

    helpButton.addEventListener('click', async () => {
      if (helpButton.disabled || (gameElement && gameElement.dataset.state !== 'active')) return;

      helpButton.disabled = true;
      isHoverHelpMessage = false;
      setStatus('');

      try {
        const result = await window.walrdloApi.useHelp();
        if (!result || typeof result.message !== 'string') {
          throw new Error('The help response was invalid.');
        }
        setBalance(result.coins);
        isHoverHelpMessage = true;
        if (isHelpHovered || helpButton.matches(':hover')) setStatus(result.message);
      } catch (error) {
        if (error.status === 409) {
          isHoverHelpMessage = true;
          if (isHelpHovered || helpButton.matches(':hover')) setStatus(error.message);
        } else {
          setStatus(error.message || 'Unable to use help right now.');
          console.error('WALRDLO help request failed:', error);
        }
      } finally {
        updateHelpAvailability();
      }
    });
  }

  loadWallet();
})();
