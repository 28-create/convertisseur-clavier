try {
  const preference = localStorage.getItem('conv-pwa-theme') || 'system';
  const dark =
    preference === 'dark' ||
    (preference === 'system' &&
      window.matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
} catch {
  // Ignore storage/matchMedia unavailability.
}
