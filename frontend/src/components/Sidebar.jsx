import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useTranslation } from 'react-i18next';
import BioPlanLogo from './BioPlanLogo';
import {
  LayoutDashboard,
  MapPin,
  Sparkles,
  BarChart3,
  Users,
  ShoppingCart,
  Leaf,
  LogOut,
  CalendarClock,
  ClipboardList,
} from 'lucide-react';

const FARMER_NAV = [
  { id: 'overview', path: '/farmer/overview', icon: LayoutDashboard, labelKey: 'overview', fallback: 'Dashboard Overview' },
  { id: 'portfolio', path: '/farmer/portfolio', icon: Leaf, labelKey: 'portfolio', fallback: 'Farm Portfolio' },
  { id: 'prediction', path: '/farmer/estimate', icon: Sparkles, labelKey: 'prediction', fallback: 'Biomass Estimate' },
  { id: 'requests', path: '/farmer/requests', icon: ClipboardList, labelKey: 'farmer.nav.requests', fallback: 'Requests & Slots' },
  { id: 'gis', path: '/farmer/gis', icon: MapPin, labelKey: 'gis', fallback: 'GIS Logistics Map' },
  { id: 'analytics', path: '/farmer/analytics', icon: BarChart3, labelKey: 'analytics', fallback: 'Biomass Analytics' },
  { id: 'matches', path: '/farmer/matches', icon: Users, labelKey: 'matches', fallback: 'Buyer Matches' },
];

const BUYER_NAV = [
  { id: 'overview', path: '/buyer/overview', icon: LayoutDashboard, labelKey: 'overview', fallback: 'Dashboard Overview' },
  { id: 'demands', path: '/buyer/demands', icon: ShoppingCart, labelKey: 'buyer.nav.requests', fallback: 'Procurement Requests' },
  { id: 'slots', path: '/buyer/slots', icon: CalendarClock, labelKey: 'buyer.nav.slots', fallback: 'Procurement Slots' },
  { id: 'matches', path: '/buyer/farms', icon: Users, labelKey: 'buyer.nav.nearbyFarmers', fallback: 'Nearby Farmers' },
  { id: 'gis', path: '/buyer/gis', icon: MapPin, labelKey: 'gis', fallback: 'GIS Supplier Map' },
  { id: 'analytics', path: '/buyer/analytics', icon: BarChart3, labelKey: 'analytics', fallback: 'Market Analytics' },
];

export default function Sidebar() {
  const { user, role, logout } = useAuth();
  const { t } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();

  const isFarmer = role === 'farmer';
  const navItems = isFarmer ? FARMER_NAV : BUYER_NAV;
  const displayName = user?.name || (isFarmer ? t('farmerAccount') : t('buyerAccount'));

  return (
    <aside className="sidebar" aria-label={t('shell.sidebarLabel')}>
      <nav className="sidebar-nav">
        <div className="sidebar-nav-item">
          <BioPlanLogo size={28} showText />
        </div>
        {navItems.map(({ id, path, icon: Icon, labelKey, fallback }) => {
          const active = location.pathname === path;
          return (
            <button
              key={id}
              type="button"
              className={`sidebar-nav-item ${active ? 'sidebar-nav-item--active' : ''}`}
              aria-current={active ? 'page' : undefined}
              onClick={() => navigate(path)}
            >
              <Icon size={18} aria-hidden="true" />
              <span>{t(labelKey, fallback)}</span>
            </button>
          );
        })}
      </nav>
      <div className="sidebar-footer">
        <span className="sidebar-user-email">{displayName}</span>
        <span className="sidebar-user-role">
          {isFarmer ? t('farmerAccount', 'Farmer account') : t('buyerAccount', 'Buyer account')}
        </span>
        <button type="button" className="sidebar-logout" onClick={logout} title={t('shell.logout')}>
          <LogOut size={16} aria-hidden="true" />
          <span>{t('shell.logout')}</span>
        </button>
      </div>
    </aside>
  );
}
