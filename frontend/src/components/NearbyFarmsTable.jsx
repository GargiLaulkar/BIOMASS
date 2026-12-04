import React from 'react';
import { useTranslation } from 'react-i18next';
import Notice from './Notice';

function getLatestBiomassQuantity(farm) {
  const preds = Array.isArray(farm?.biomass_predictions) ? farm.biomass_predictions : [];
  const latest = preds.reduce((best, cur) => {
    if (cur?.biomass_quantity == null || !Number.isFinite(Number(cur.biomass_quantity))) {
      return best;
    }
    if (!best) return cur;
    if (cur.id != null && best.id != null) {
      return cur.id > best.id ? cur : best;
    }
    return cur;
  }, null);
  return latest ? Number(latest.biomass_quantity).toFixed(2) : null;
}

function getCropNames(farm) {
  const entries = Array.isArray(farm?.farm_crops) ? farm.farm_crops : [];
  const names = entries
    .map((entry) => entry?.crop?.crop_name)
    .filter((name) => typeof name === 'string' && name.trim().length > 0);
  return names.join(', ');
}

export default function NearbyFarmsTable({
  farms = [],
  radiusKm,
  loading = false,
  error = null,
  selectedId = null,
  onSelect,
}) {
  const { t } = useTranslation();

  if (loading) {
    return <Notice kind="info">{t('buyer.nearby.loading')}</Notice>;
  }

  if (error) {
    return <Notice kind="error">{error}</Notice>;
  }

  if (!farms || farms.length === 0) {
    return <Notice kind="info">{t('noSuppliers', { radius: radiusKm })}</Notice>;
  }

  return (
    <div className="table-wrap">
      <table className="fe05-table fe06-table">
        <caption>{t('buyer.nearby.caption')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('buyer.nearby.rowNumber')}</th>
            <th scope="col">{t('buyer.nearby.farmerName')}</th>
            <th scope="col">{t('buyer.nearby.farmName')}</th>
            <th scope="col">{t('buyer.nearby.district')}</th>
            <th scope="col">{t('buyer.nearby.state')}</th>
            <th scope="col">{t('buyer.nearby.crop')}</th>
            <th scope="col">{t('buyer.nearby.estimatedBiomass')}</th>
            <th scope="col">{t('buyer.nearby.distance')}</th>
            <th scope="col">{t('buyer.nearby.contact')}</th>
          </tr>
        </thead>
        <tbody>
          {farms.map((farm, index) => {
            const isSelected = selectedId != null && farm.id === selectedId;
            const cropNames = getCropNames(farm);
            const biomass = getLatestBiomassQuantity(farm);
            const distance =
              farm.distance_km != null && Number.isFinite(Number(farm.distance_km))
                ? Number(farm.distance_km).toFixed(1)
                : null;

            return (
              <tr key={farm.id ?? index} className={isSelected ? 'fe05-row-selected' : undefined}>
                <th scope="row">
                  <button
                    type="button"
                    className="fe06-row-btn"
                    aria-pressed={isSelected}
                    aria-label={t('buyer.nearby.selectRow', { index: index + 1 })}
                    onClick={onSelect ? () => onSelect(farm.id) : undefined}
                  >
                    {index + 1}
                  </button>
                </th>
                <td>{farm.farmer_name || t('buyer.notAvailable')}</td>
                <td>{farm.farm_name || t('buyer.notAvailable')}</td>
                <td>{farm.district || t('buyer.notAvailable')}</td>
                <td>{farm.state || t('buyer.notAvailable')}</td>
                <td>{cropNames || t('buyer.notAvailable')}</td>
                <td>{biomass !== null ? `${biomass} t` : t('buyer.nearby.notEstimated')}</td>
                <td>{distance !== null ? `${distance} km` : t('buyer.notAvailable')}</td>
                <td>{farm.farmer_contact || t('buyer.nearby.contactOnApply')}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
