import React from 'react';
import { Link } from 'react-router-dom';
import { Sparkles, TrendingUp, MapPin, Zap, ArrowRight, Leaf, Factory } from 'lucide-react';
import { useTranslation } from 'react-i18next';

export default function LandingPage() {
  const { t } = useTranslation();
  return (
    <div style={{ maxWidth: '1200px', margin: '0 auto', padding: '4rem 2rem' }}>
      {/* Hero Section */}
      <div style={{ textAlign: 'center', maxWidth: '800px', margin: '0 auto 4rem' }}>
        <div style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '0.5rem',
          padding: '0.4rem 1rem',
          borderRadius: 'var(--radius-full)',
          background: 'rgba(16, 185, 129, 0.12)',
          border: '1px solid rgba(16, 185, 129, 0.3)',
          color: 'var(--emerald-600)',
          fontSize: '0.9rem',
          fontWeight: 600,
          marginBottom: '1.5rem'
        }}>
          <Sparkles size={16} />
          <span>{t('nextGenPlatform')}</span>
        </div>

        <h1 style={{ fontSize: '3.5rem', lineHeight: 1.15, marginBottom: '1.5rem' }}>
          {t('heroTitle')} <br />
          <span style={{ background: 'linear-gradient(135deg, #34d399, #10b981)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>
            {t('heroGradient')}
          </span>
        </h1>

        <p style={{ fontSize: '1.15rem', color: 'var(--text-secondary)', marginBottom: '2.5rem', lineHeight: 1.6 }}>
          {t('heroSubtitle')}
        </p>

        <div style={{ display: 'flex', gap: '1rem', justifyContent: 'center' }}>
          <Link to="/login" className="btn btn-primary" style={{ padding: '0.75rem 1.5rem', fontSize: '1rem' }}>
            {t('getStarted')} <ArrowRight size={18} />
          </Link>
          <a href="#how-it-works" className="btn btn-secondary" style={{ padding: '0.75rem 1.5rem', fontSize: '1rem' }}>
            {t('learnMore')}
          </a>
        </div>
      </div>

      {/* Feature Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1.5rem', marginBottom: '5rem' }}>
        <div className="glass-panel" style={{ padding: '2rem' }}>
          <div style={{ color: 'var(--emerald-500)', marginBottom: '1rem', background: 'var(--forest-100)', width: '48px', height: '48px', borderRadius: '12px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <TrendingUp size={24} />
          </div>
          <h3 style={{ marginBottom: '0.5rem', fontSize: '1.25rem' }}>{t('aiForecastTitle')}</h3>
          <p style={{ color: 'var(--text-secondary)', lineHeight: 1.5 }}>
            {t('aiForecastDesc')}
          </p>
        </div>

        <div className="glass-panel" style={{ padding: '2rem' }}>
          <div style={{ color: 'var(--amber-500)', marginBottom: '1rem', background: 'var(--wheat-100)', width: '48px', height: '48px', borderRadius: '12px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <MapPin size={24} />
          </div>
          <h3 style={{ marginBottom: '0.5rem', fontSize: '1.25rem' }}>{t('gisEngineTitle')}</h3>
          <p style={{ color: 'var(--text-secondary)', lineHeight: 1.5 }}>
            {t('gisEngineDesc')}
          </p>
        </div>

        <div className="glass-panel" style={{ padding: '2rem' }}>
          <div style={{ color: 'var(--blue-500)', marginBottom: '1rem', background: '#eee4da', width: '48px', height: '48px', borderRadius: '12px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <Zap size={24} />
          </div>
          <h3 style={{ marginBottom: '0.5rem', fontSize: '1.25rem' }}>{t('dynamicMatchTitle')}</h3>
          <p style={{ color: 'var(--text-secondary)', lineHeight: 1.5 }}>
            {t('dynamicMatchDesc')}
          </p>
        </div>
      </div>

      {/* How it Works Section */}
      <div id="how-it-works" style={{ background: 'var(--bg-card-solid)', borderRadius: '24px', padding: '4rem 3rem', border: '1px solid var(--border-subtle)', textAlign: 'center' }}>
        <h2 style={{ marginBottom: '3rem' }}>{t('howItWorks')}</h2>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '2rem', position: 'relative' }}>
          {/* Decorative connector line on desktop */}
          <div style={{ position: 'absolute', top: '32px', left: '10%', right: '10%', height: '2px', background: 'var(--border-subtle)', zIndex: 0, '@media (max-width: 768px)': { display: 'none' } }} />

          <div style={{ position: 'relative', zIndex: 1 }}>
            <div style={{ width: '64px', height: '64px', borderRadius: '50%', background: 'var(--forest-100)', color: 'var(--forest-700)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '1.5rem', fontWeight: 'bold', margin: '0 auto 1.5rem', border: '4px solid var(--bg-card-solid)' }}>
              1
            </div>
            <h4 style={{ fontSize: '1.1rem', marginBottom: '0.5rem' }}>{t('registerFarmTitle')}</h4>
            <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>{t('registerFarmDesc')}</p>
          </div>

          <div style={{ position: 'relative', zIndex: 1 }}>
            <div style={{ width: '64px', height: '64px', borderRadius: '50%', background: 'var(--wheat-100)', color: 'var(--wheat-700)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '1.5rem', fontWeight: 'bold', margin: '0 auto 1.5rem', border: '4px solid var(--bg-card-solid)' }}>
              2
            </div>
            <h4 style={{ fontSize: '1.1rem', marginBottom: '0.5rem' }}>{t('aiPredictionTitle')}</h4>
            <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>{t('aiPredictionDesc')}</p>
          </div>

          <div style={{ position: 'relative', zIndex: 1 }}>
            <div style={{ width: '64px', height: '64px', borderRadius: '50%', background: '#eee4da', color: 'var(--soil-700)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '1.5rem', fontWeight: 'bold', margin: '0 auto 1.5rem', border: '4px solid var(--bg-card-solid)' }}>
              3
            </div>
            <h4 style={{ fontSize: '1.1rem', marginBottom: '0.5rem' }}>{t('spatialMatchTitle')}</h4>
            <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>{t('spatialMatchDesc')}</p>
          </div>

          <div style={{ position: 'relative', zIndex: 1 }}>
            <div style={{ width: '64px', height: '64px', borderRadius: '50%', background: 'var(--emerald-100)', color: 'var(--emerald-700)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '1.5rem', fontWeight: 'bold', margin: '0 auto 1.5rem', border: '4px solid var(--bg-card-solid)' }}>
              4
            </div>
            <h4 style={{ fontSize: '1.1rem', marginBottom: '0.5rem' }}>{t('procurementTitle')}</h4>
            <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>{t('procurementDesc')}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
