import React from 'react';
import { Outlet, Navigate } from 'react-router-dom';
import Sidebar from '../components/Sidebar';
import UtilityBar from '../components/UtilityBar';
import Breadcrumb from '../components/Breadcrumb';
import SiteFooter from '../components/SiteFooter';
import BioPlanLogo from '../components/BioPlanLogo';
import BioPlanChat from '../components/BioPlanChat';
import { useAuth } from '../context/AuthContext';
import { useTranslation } from 'react-i18next';

export default function AuthLayout() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();

  if (!user) {
    return <Navigate to="/" replace />;
  }

  const displayName =
    user.name || (user.role === 'farmer' ? t('farmerAccount') : t('buyerAccount'));

  return (
    <div className="app-shell authenticated-shell">
      <a className="skip-link" href="#main-content">{t('shell.skipToMain')}</a>
      <div className="tricolour-strip" aria-hidden="true"><span /><span /><span /></div>
      <UtilityBar />
      <header className="auth-header">
        <div className="auth-header__inner">
          <BioPlanLogo size={40} />
          <strong className="auth-header__title">BioPlan AI</strong>
          <div className="auth-header__identity">
            <span className="auth-header__username">{displayName}</span>
            <span className="auth-header__role">{user.role === 'farmer' ? t('farmer') : t('buyer')}</span>
            <button type="button" className="btn btn-secondary btn-sm" onClick={logout}>
              {t('shell.logout')}
            </button>
          </div>
        </div>
      </header>
      <div className="auth-body">
        <Sidebar />
        <main id="main-content" tabIndex="-1" className="auth-main">
          <Breadcrumb />
          <Outlet />
        </main>
      </div>
      <SiteFooter />
      <BioPlanChat />
    </div>
  );
}
