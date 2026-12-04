import React from 'react';
import { useTranslation } from 'react-i18next';
import RegisterForm from '../components/RegisterForm';

export default function BuyerRegister() {
  const { t } = useTranslation();
  return (
    <div className="fe03b-auth-page">
      <div className="glass-panel fe03b-auth-card">
        <h2>{t('auth.buyerRegisterTitle')}</h2>
        <RegisterForm role="buyer" />
      </div>
    </div>
  );
}
