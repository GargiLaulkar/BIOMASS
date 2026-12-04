import React from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

export default function LandingPage() {
  const { t } = useTranslation();

  return (
    <div className="landing-page">
      <section className="landing-portal-choice" aria-labelledby="landing-heading">
        <h1 id="landing-heading">BioPlan AI</h1>
        <div className="landing-login-grid">
          <div className="landing-login-box">
            <h2>{t('landing.login.farmerHeading')}</h2>
            <p>{t('landing.login.farmerDescription')}</p>
            <div className="landing-login-actions">
              <Link className="btn btn-green" to="/farmer/login">{t('landing.login.farmerLogin')}</Link>
            </div>
          </div>
          <div className="landing-login-box">
            <h2>{t('landing.login.buyerHeading')}</h2>
            <p>{t('landing.login.buyerDescription')}</p>
            <div className="landing-login-actions">
              <Link className="btn btn-primary" to="/buyer/login">{t('landing.login.buyerLogin')}</Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
