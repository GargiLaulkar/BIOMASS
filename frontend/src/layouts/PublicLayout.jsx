import React from 'react';
import { Outlet, Link, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import UtilityBar from '../components/UtilityBar';
import SiteFooter from '../components/SiteFooter';
import BioPlanLogo from '../components/BioPlanLogo';

export default function PublicLayout() {
  const { t } = useTranslation();
  const location = useLocation();
  const isActive = (path) => location.pathname === path;

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">{t('shell.skipToMain')}</a>
      <div className="tricolour-strip" aria-hidden="true">
        <span /><span /><span />
      </div>
      <UtilityBar />
      <header className="public-header">
        <div className="public-header__inner">
          <BioPlanLogo size={48} />
          <div>
            <div className="public-header__title">BioPlan AI</div>
            <p>{t('shell.instituteLine')}</p>
          </div>
        </div>
      </header>
      <nav className="public-menu" aria-label={t('shell.publicMenuLabel')}>
        <div className="public-menu__inner">
          <Link to="/" aria-current={isActive('/') ? 'page' : undefined}>{t('shell.home')}</Link>
          <Link to="/farmer/login" aria-current={isActive('/farmer/login') ? 'page' : undefined}>{t('auth.farmerLogin')}</Link>
          <Link to="/buyer/login" aria-current={isActive('/buyer/login') ? 'page' : undefined}>{t('auth.buyerLogin')}</Link>
        </div>
      </nav>
      <main id="main-content" tabIndex="-1" className="public-main">
        <Outlet />
      </main>
      <SiteFooter />
    </div>
  );
}
