(() => {
  const allowed = ['ssq', 'really'].map(x => x + '.sinyu1012.cn');
  if (!allowed.includes(location.hostname) || navigator.doNotTrack === '1' ||
      navigator.globalPrivacyControl || window.__siteMetrics) return;
  if (!['/', '/index.html', '/zh/', '/zh/index.html'].includes(location.pathname)) return;
  window.__siteMetrics = true;
  const test = new URLSearchParams(location.search).get('analytics_test') === '1';
  fetch('https://www.sinyu1012.cn/dashboard-collect', {
    method: 'POST', credentials: 'omit', mode: 'no-cors', referrerPolicy: 'no-referrer',
    keepalive: true, body: JSON.stringify({path: '/', test})
  }).catch(() => {});
})();
