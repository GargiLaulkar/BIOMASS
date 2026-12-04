import React from 'react';
import { useTranslation } from 'react-i18next';

export default function SiteFooter() {
  const { t } = useTranslation();
  return (
    <footer className="site-footer">
      <div className="site-footer__inner">
        <p>{t('shell.footerDisclaimer')}</p>
      </div>
    </footer>
  );
}
