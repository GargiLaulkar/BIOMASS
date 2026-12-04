import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

const languages = [
  { code: 'en', label: 'English', lang: 'en' },
  { code: 'hi', label: 'हिन्दी', lang: 'hi' },
  { code: 'mr', label: 'मराठी', lang: 'mr' },
];

const TEXT_SIZE_STORAGE_KEY = 'bioplan_text_size';
const TEXT_SIZES = [
  { key: 'small', symbol: 'A\u2212', labelKey: 'common.textSize.decrease' },
  { key: 'normal', symbol: 'A', labelKey: 'common.textSize.normal' },
  { key: 'large', symbol: 'A+', labelKey: 'common.textSize.increase' },
];

function readSavedTextSize() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      const saved = window.localStorage.getItem(TEXT_SIZE_STORAGE_KEY);
      if (saved === 'small' || saved === 'normal' || saved === 'large') {
        return saved;
      }
    }
  } catch {
    // Ignore storage read errors in restricted environments.
  }
  return 'normal';
}

export default function UtilityBar() {
  const { t, i18n } = useTranslation();
  const current = i18n.language?.split('-')[0] || 'en';
  const [textSize, setTextSize] = useState(readSavedTextSize);

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.dataset.textSize = textSize;
    }
    try {
      if (typeof window !== 'undefined' && window.localStorage) {
        window.localStorage.setItem(TEXT_SIZE_STORAGE_KEY, textSize);
      }
    } catch {
      // Ignore storage write errors in restricted environments.
    }
  }, [textSize]);

  useEffect(() => {
    const syncHtmlLang = (lng) => {
      if (typeof document !== 'undefined') {
        document.documentElement.lang = (lng || 'en').split('-')[0];
      }
    };
    syncHtmlLang(i18n.language);
    if (typeof i18n?.on === 'function') {
      i18n.on('languageChanged', syncHtmlLang);
      return () => {
        i18n.off('languageChanged', syncHtmlLang);
      };
    }
    return undefined;
  }, [i18n]);

  return (
    <div className="utility-bar">
      <div className="utility-bar__inner">
        <nav className="language-options" aria-label={t('language')}>
          {languages.map((item) => (
            <button
              key={item.code}
              type="button"
              lang={item.lang}
              aria-current={current === item.code ? 'true' : undefined}
              className={current === item.code ? 'language-option language-option--active' : 'language-option'}
              onClick={() => i18n.changeLanguage(item.code)}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <div
          className="text-size-controls"
          role="group"
          aria-label={t('common.textSize.groupLabel')}
        >
          {TEXT_SIZES.map((item) => {
            const isActive = textSize === item.key;
            const isAtBoundary =
              (item.key === 'small' && isActive) ||
              (item.key === 'large' && isActive);
            return (
              <button
                key={item.key}
                type="button"
                className={
                  isActive
                    ? 'text-size-btn text-size-btn--active'
                    : 'text-size-btn'
                }
                aria-label={t(item.labelKey)}
                aria-pressed={isActive}
                aria-disabled={isAtBoundary ? 'true' : undefined}
                onClick={() => {
                  if (!isActive) setTextSize(item.key);
                }}
              >
                {item.symbol}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
