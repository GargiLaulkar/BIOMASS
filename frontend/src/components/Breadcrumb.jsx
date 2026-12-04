import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';

export default function Breadcrumb() {
  const { t } = useTranslation();
  const { role } = useAuth();
  const location = useLocation();
  const p = location.pathname;

  const homePath = role === 'farmer' ? '/farmer/overview' : '/buyer/overview';

  let section = t('shell.breadcrumbDashboard');
  if (p.includes('/portfolio')) section = t('portfolio');
  else if (p.includes('/estimate') || p.includes('/prediction')) section = t('shell.breadcrumbPrediction');
  else if (p.includes('/requests')) section = t('farmer.nav.requests');
  else if (p.includes('/demands')) section = t('buyer.nav.requests');
  else if (p.includes('/slots')) section = t('buyer.nav.slots');
  else if (p.includes('/farms')) section = t('buyer.nav.nearbyFarmers');
  else if (p.includes('/gis')) section = t('shell.breadcrumbGIS');
  else if (p.includes('/analytics')) section = t('shell.breadcrumbAnalytics');
  else if (p.includes('/matches')) section = t('matches');

  return (
    <nav className="breadcrumb" aria-label={t('shell.breadcrumbLabel')}>
      <ol>
        <li><Link to={homePath}>{t('shell.home')}</Link></li>
        <li aria-current="page">{section}</li>
      </ol>
    </nav>
  );
}
