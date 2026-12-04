import React from 'react';
import { useTranslation } from 'react-i18next';

export default function MapLegend({ primaryRole = 'farm', radiusKm = null }) {
  const { t } = useTranslation();
  const primarySymbol = primaryRole === 'facility' ? t('map.symbolFacility') : t('map.symbolFarm');
  const primaryLabel =
    primaryRole === 'facility' ? t('map.legendPrimaryFacility') : t('map.legendPrimaryFarm');
  const radiusLabel =
    radiusKm != null
      ? t('map.legendRadiusWithKm', { radius: radiusKm })
      : t('map.legendRadius');

  return (
    <div className="fe07-legend" role="region" aria-label={t('map.legendHeading')}>
      <div className="fe07-legend__items">
        <div className="fe07-legend__item">
          <span className="fe07-marker fe07-marker--primary fe07-legend__symbol" aria-hidden="true">
            {primarySymbol}
          </span>
          <span>{primaryLabel}</span>
        </div>
        <div className="fe07-legend__item">
          <span className="fe07-marker fe07-marker--result fe07-legend__symbol" aria-hidden="true">
            1
          </span>
          <span>{t('map.legendResult')}</span>
        </div>
        <div className="fe07-legend__item">
          <span
            className="fe07-marker fe07-marker--result fe07-marker--selected fe07-legend__symbol"
            aria-hidden="true"
          >
            1
          </span>
          <span>{t('map.legendSelected')}</span>
        </div>
        <div className="fe07-legend__item">
          <span className="fe07-legend__ring" aria-hidden="true" />
          <span>{radiusLabel}</span>
        </div>
      </div>
      <p className="fe07-legend__note">{t('map.straightLineNote')}</p>
    </div>
  );
}
