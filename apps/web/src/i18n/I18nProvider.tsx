import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { messages, type MessageKey } from './strings';

type Lang = 'en' | 'ar';

type I18nContextValue = {
  lang: Lang;
  toggleLang: () => void;
  t: (key: MessageKey) => string;
};

const STORAGE_KEY = 'meridian.lang';

const I18nContext = createContext<I18nContextValue | null>(null);

function readInitialLang(): Lang {
  if (typeof window === 'undefined') return 'en';
  const stored = window.localStorage.getItem(STORAGE_KEY);
  return stored === 'ar' ? 'ar' : 'en';
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(readInitialLang);

  useEffect(() => {
    const root = document.documentElement;
    root.lang = lang;
    // RTL flip also visually reverses flex row ordering (design_README).
    root.dir = lang === 'ar' ? 'rtl' : 'ltr';
    window.localStorage.setItem(STORAGE_KEY, lang);
  }, [lang]);

  const toggleLang = useCallback(() => {
    setLang((current) => (current === 'ar' ? 'en' : 'ar'));
  }, []);

  const value = useMemo<I18nContextValue>(
    () => ({ lang, toggleLang, t: (key) => messages[lang][key] }),
    [lang, toggleLang],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (ctx === null) throw new Error('useI18n must be used within I18nProvider');
  return ctx;
}
