(function () {
  const TOKEN_KEY = 'trek_token';
  const http = axios.create({ baseURL: '/api' });

  http.interceptors.request.use(function (config) {
    const t = localStorage.getItem(TOKEN_KEY);
    if (t) config.headers.Authorization = 'Bearer ' + t;
    return config;
  });

  window.API = {
    setToken(t) { localStorage.setItem(TOKEN_KEY, t); },
    clearToken() { localStorage.removeItem(TOKEN_KEY); },
    getToken() { return localStorage.getItem(TOKEN_KEY); },
    http,
    get: (url, params) => http.get(url, { params }).then((r) => r.data),
    post: (url, body) => http.post(url, body).then((r) => r.data),
    put: (url, body) => http.put(url, body).then((r) => r.data),
    del: (url) => http.delete(url).then((r) => r.data),
  };
})();
