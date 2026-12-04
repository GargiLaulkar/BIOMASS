import React from 'react';
import { useTranslation } from 'react-i18next';

export default function SiteFooter() {
  const { t } = useTranslation();
  const buildDate = typeof __BUILD_DATE__ !== 'undefined' ? __BUILD_DATE__ : '';
  return (
    <footer className="site-footer">
      <div className="site-footer__inner">
        <p>{t('shell.footerDisclaimer')}</p>
        {buildDate && <p>{t('shell.lastUpdated', { date: buildDate })}</p>}
      </div>
    </footer>
  );
}
