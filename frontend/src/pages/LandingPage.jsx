import React from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { ArrowRight, Factory, Leaf, Sprout } from 'lucide-react';

export default function LandingPage() {
  const { t } = useTranslation();

  return (
    <div className="landing-page">
      <section className="landing-hero" aria-labelledby="landing-heading">
        <div className="landing-hero__content">
          <p className="landing-hero__eyebrow"><Leaf size={16} aria-hidden="true" /> BioPlan AI</p>
          <h1 id="landing-heading">{t('landing.heading')}</h1>
          <p className="landing-hero__lead">{t('landing.statementOne')}</p>
          <p className="landing-hero__detail">{t('landing.statementTwo')}</p>
          <a className="landing-hero__link" href="#portals">
            {t('landing.login.heading')} <ArrowRight size={17} aria-hidden="true" />
          </a>
        </div>
        <div className="landing-hero__visual" aria-hidden="true">
          <div className="landing-sun" />
          <div className="landing-hills landing-hills--far" />
          <div className="landing-hills landing-hills--near" />
          <div className="landing-field landing-field--one" />
          <div className="landing-field landing-field--two" />
          <div className="landing-field landing-field--three" />
          <div className="landing-crop landing-crop--one" />
          <div className="landing-crop landing-crop--two" />
          <div className="landing-crop landing-crop--three" />
        </div>
      </section>

      <section id="portals" className="landing-portals" aria-labelledby="portal-heading">
        <div className="landing-portals__heading">
          <p className="landing-section__eyebrow">BioPlan AI</p>
          <h2 id="portal-heading">{t('landing.login.heading')}</h2>
        </div>
        <div className="landing-login-grid">
          <article className="landing-login-box landing-login-box--farmer">
            <div className="landing-login-box__icon"><Sprout size={26} aria-hidden="true" /></div>
            <p className="landing-login-box__label">{t('farmerPortal')}</p>
            <h3>{t('landing.login.farmerHeading')}</h3>
            <p>{t('landing.login.farmerDescription')}</p>
            <div className="landing-login-actions">
              <Link className="btn btn-green" to="/farmer/login">
                {t('landing.login.farmerLogin')} <ArrowRight size={17} aria-hidden="true" />
              </Link>
              <Link className="landing-text-link" to="/farmer/register">{t('landing.login.farmerRegister')}</Link>
            </div>
          </article>
          <article className="landing-login-box landing-login-box--buyer">
            <div className="landing-login-box__icon"><Factory size={26} aria-hidden="true" /></div>
            <p className="landing-login-box__label">{t('buyerPortal')}</p>
            <h3>{t('landing.login.buyerHeading')}</h3>
            <p>{t('landing.login.buyerDescription')}</p>
            <div className="landing-login-actions">
              <Link className="btn btn-primary" to="/buyer/login">
                {t('landing.login.buyerLogin')} <ArrowRight size={17} aria-hidden="true" />
              </Link>
              <Link className="landing-text-link" to="/buyer/register">{t('landing.login.buyerRegister')}</Link>
            </div>
          </article>
        </div>
      </section>
    </div>
  );
}
