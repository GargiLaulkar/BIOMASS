import React from 'react';
import { useTranslation } from 'react-i18next';
import Notice from './Notice';

export default function NearbyBuyersTable({
  buyers = [],
  selectedId = null,
  onSelect,
}) {
  const { t } = useTranslation();

  if (!buyers || buyers.length === 0) {
    return <Notice kind="info">{t('map.noResults')}</Notice>;
  }

  return (
    <div className="table-wrap">
      <table className="fe05-table fe06-table">
        <caption>{t('map.resultsCaption')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('map.rowNumber')}</th>
            <th scope="col">{t('map.company')}</th>
            <th scope="col">{t('map.distanceStraightLine')}</th>
            <th scope="col">{t('map.contactInfo')}</th>
          </tr>
        </thead>
        <tbody>
          {buyers.map((buyer, index) => {
            const isSelected = selectedId != null && buyer.id === selectedId;
            const distance =
              buyer.distance_km != null && Number.isFinite(Number(buyer.distance_km))
                ? `${Number(buyer.distance_km).toFixed(1)} km`
                : '—';
            const contact =
              typeof buyer.contact_information === 'string' && buyer.contact_information.trim().length > 0
                ? buyer.contact_information
                : '—';

            return (
              <tr key={buyer.id ?? index} className={isSelected ? 'fe05-row-selected' : undefined}>
                <th scope="row">
                  <button
                    type="button"
                    className="fe06-row-btn"
                    aria-pressed={isSelected}
                    aria-label={t('map.selectMarker', {
                      index: index + 1,
                      name: buyer.company_name || t('map.unknownFacility'),
                    })}
                    onClick={onSelect ? () => onSelect(buyer.id) : undefined}
                  >
                    {index + 1}
                  </button>
                </th>
                <td>{buyer.company_name || t('map.unknownFacility')}</td>
                <td>{distance}</td>
                <td>{contact}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
