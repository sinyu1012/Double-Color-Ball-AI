(() => {
  const allowed = ['ssq', 'really'].map(x => x + '.sinyu1012.cn');
  if (!allowed.includes(location.hostname) || navigator.doNotTrack === '1' ||
      navigator.globalPrivacyControl || window.__siteMetrics) return;
  const ssq = location.hostname === 'ssq.sinyu1012.cn';
  if (ssq ? !/^\/(?:(?:performance|draws(?:\/\d{7})?)\/)?(?:index\.html)?$/.test(location.pathname)
          : !['/', '/index.html', '/zh/', '/zh/index.html'].includes(location.pathname)) return;
  const via = ssq && new URLSearchParams(location.search).get('ssq_entry') === 'vercel';
  if (via) {
    const clean = new URL(location.href);
    clean.searchParams.delete('ssq_entry');
    history.replaceState(history.state, '', clean);
  }
  window.__siteMetrics = true;
  const test = new URLSearchParams(location.search).get('analytics_test') === '1';
  fetch('https://www.sinyu1012.cn/dashboard-collect', {
    method: 'POST', credentials: 'omit', mode: 'no-cors', referrerPolicy: 'no-referrer',
    keepalive: true, body: JSON.stringify({source: (() => {
    try {
      if (!document.referrer) return 'direct';
      const url = new URL(document.referrer);
      const host = url.hostname;
      if (host === location.hostname) return 'internal';
      if (!/^https?:$/.test(url.protocol) || host.length > 253 ||
          !/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$/.test(host) ||
          /\.(?:local|internal|localhost|lan|home|test)$/.test(host)) return 'other';
      return host;
    } catch { return 'other'; }
  })(), via, path: '/', test})
  }).catch(() => {});
})();
