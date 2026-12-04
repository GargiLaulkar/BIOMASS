import React from 'react';
import { useTranslation } from 'react-i18next';
import LoginForm from '../components/LoginForm';

export default function BuyerLogin() {
  const { t } = useTranslation();
  return (
    <div className="fe03b-auth-page">
      <div className="glass-panel fe03b-auth-card">
        <h2>{t('auth.buyerLoginTitle')}</h2>
        <LoginForm role="buyer" />
      </div>
    </div>
  );
}
