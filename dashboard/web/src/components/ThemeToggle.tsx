import { useEffect, useState } from 'react';
import { SunMoon } from 'lucide-react';

const themeKey = 'cloudsentinel-theme';

export function ThemeToggle() {
  const [dark, setDark] = useState(() => {
    try {
      return localStorage.getItem(themeKey) === 'dark';
    } catch {
      return false;
    }
  });
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    try {
      localStorage.setItem(themeKey, dark ? 'dark' : 'light');
    } catch {
      // Theme changes still work without browser storage.
    }
  }, [dark]);
  return (
    <button type="button" className="fr-button fr-theme-toggle" aria-pressed={dark}
      onClick={() => setDark(!dark)}>
      <SunMoon size={16} strokeWidth={1.5} aria-hidden="true" /> Dark theme
    </button>
  );
}
