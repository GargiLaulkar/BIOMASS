import React from 'react';
import { useTranslation } from 'react-i18next';
import RegisterForm from '../components/RegisterForm';

export default function FarmerRegister() {
  const { t } = useTranslation();
  return (
    <div className="fe03b-auth-page">
      <div className="glass-panel fe03b-auth-card">
        <h2>{t('auth.farmerRegisterTitle')}</h2>
        <RegisterForm role="farmer" />
      </div>
    </div>
  );
}
