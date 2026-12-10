(() => {
  const balanceElement = document.getElementById('walrdlo-wallet-balance');
  const helpButton = document.getElementById('walrdlo-help-button');
  const statusElement = document.getElementById('walrdlo-wallet-status');
  const gameElement = document.getElementById('walrdlo-game');

  if (!balanceElement || !statusElement) return;

  let authenticated = false;
  let hasPaidForHelp = false;
  let isHelpRequestPending = false;
  let isHelpHovered = false;
  let isHelpTooltipVisible = false;
  let hasHelpFeedback = false;
  let suppressTooltipUntilPointerLeaves = false;
  const HELP_HOVER_MESSAGE = ' +1m -20 coins ';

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
      helpButton.disabled = hasPaidForHelp || isHelpRequestPending || !authenticated ||
        Boolean(gameElement && gameElement.dataset.state !== 'active');
      helpButton.classList.toggle('is-locked', hasPaidForHelp);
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
      if (!hasPaidForHelp && !suppressTooltipUntilPointerLeaves && !hasHelpFeedback && statusElement.hidden) {
        setStatus(HELP_HOVER_MESSAGE);
        isHelpTooltipVisible = true;
      }
    });
    helpButton.addEventListener('mouseleave', () => {
      isHelpHovered = false;
      suppressTooltipUntilPointerLeaves = false;
      if (isHelpTooltipVisible || hasHelpFeedback) {
        isHelpTooltipVisible = false;
        hasHelpFeedback = false;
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
      if (hasPaidForHelp || isHelpRequestPending || helpButton.disabled ||
          (gameElement && gameElement.dataset.state !== 'active')) return;

      isHelpRequestPending = true;
      updateHelpAvailability();
      suppressTooltipUntilPointerLeaves = isHelpHovered;
      isHelpTooltipVisible = false;
      hasHelpFeedback = false;
      setStatus('');

      try {
        const result = await window.walrdloApi.useHelp();
        if (!result || typeof result.message !== 'string') {
          throw new Error('The help response was invalid.');
        }
        hasPaidForHelp = true;
        setBalance(result.coins);
        window.dispatchEvent(new CustomEvent('walrdlo:help-used'));
      } catch (error) {
        hasHelpFeedback = true;
        if (error.status === 409) {
          setStatus(error.message);
        } else {
          setStatus(error.message || 'Unable to use help right now.');
          console.error('WALRDLO help request failed:', error);
        }
      } finally {
        isHelpRequestPending = false;
        updateHelpAvailability();
      }
    });
  }

  loadWallet();
})();
