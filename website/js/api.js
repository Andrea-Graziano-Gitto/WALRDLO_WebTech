(() => {
  async function request(url, options = {}) {
    const response = await fetch(url, {
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...(options.headers || {})
      },
      ...options
    });

    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(data.error || `Request failed (${response.status})`);
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  }

  window.walrdloApi = {
    getLevels() {
      return request('/api/levels', { method: 'GET', cache: 'no-store' });
    },
    selectMode(mode) {
      return request(`/api/mode/${encodeURIComponent(mode)}`, {
        method: 'POST',
        body: JSON.stringify({ mode })
      });
    },
    getScene(mode, levelId) {
      const params = new URLSearchParams({ mode: mode || 'daily' });
      if (levelId) params.set('level', String(levelId));
      return request(`/api/game/scene?${params.toString()}`, { method: 'GET', cache: 'no-store' });
    },
    startGame(payload) {
      return request('/api/game/start', {
        method: 'POST',
        body: JSON.stringify(payload || {})
      });
    },
    completeGame(payload) {
      return request('/api/game/complete', {
        method: 'POST',
        body: JSON.stringify(payload || {})
      });
    },
    getDailyLeaderboard() {
      return request('/api/leaderboard/daily', { method: 'GET', cache: 'no-store' });
    },
    getMe() {
      return request('/api/auth/me', { method: 'GET', cache: 'no-store' });
    },
    login(identifier, password) {
      return request('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ identifier, password })
      });
    },
    register(username, password) {
      return request('/api/auth/register', {
        method: 'POST',
        body: JSON.stringify({ username, password })
      });
    },
    logout() {
      return request('/api/auth/logout', { method: 'POST' });
    },
    deleteAccount() {
      return request('/api/auth/account', { method: 'DELETE' });
    },
    useHelp() {
      return request('/api/profile/help', { method: 'POST' });
    }
  };
})();
