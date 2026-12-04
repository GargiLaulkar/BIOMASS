import React from 'react';
import { useTranslation } from 'react-i18next';
import Notice from './Notice';

const fixed2 = (value) => {
  if (value == null || !Number.isFinite(Number(value))) return null;
  return Number(value).toFixed(2);
};

export default function PredictionSummary({ prediction, farm }) {
  const { t } = useTranslation();
  if (!prediction?.biomass_prediction) return null;

  const biomass = prediction.biomass_prediction;
  const inputs = biomass.inputs_used || prediction.inputs_used || null;
  const uncertainty = biomass.uncertainty || prediction.uncertainty || null;
  const farmCrops = farm?.farm_crops || farm?.crops || [];
  const cropEntry = farmCrops.find((entry) => entry.crop) || farmCrops[0] || null;
  const cropName = prediction.crop_name || cropEntry?.crop?.crop_name || cropEntry?.crop_name || null;
  const area = prediction.cultivated_area ?? cropEntry?.cultivated_area ?? farm?.area ?? null;
  const yieldValue = prediction.yield_prediction;
  const residueRatio = prediction.residue_ratio;
  const recoveryFactor = prediction.recovery_factor;
  const biomassQuantity = biomass.biomass_quantity;
  const missingFormulaFactor =
    fixed2(yieldValue) === null ||
    fixed2(area) === null ||
    fixed2(residueRatio) === null ||
    fixed2(recoveryFactor) === null;
  const fallback = inputs?.source === 'default_fallback';

  return (
    <div className="fe05-prediction-summary">
      {fallback && inputs && (
        <Notice kind="error">
          {t('farmer.prediction.fallbackNotice', {
            temperature: fixed2(inputs.temperature_c),
            rainfall: fixed2(inputs.rainfall_mm),
          })}
        </Notice>
      )}

      <section className="fe05-panel" aria-labelledby="fe05-calculation-heading">
        <h3 id="fe05-calculation-heading">{t('farmer.prediction.calculationHeading')}</h3>
        <div className="table-wrap">
          <table className="fe05-table">
            <caption>{t('farmer.prediction.calculationCaption')}</caption>
            <thead>
              <tr>
                <th scope="col">{t('farmer.prediction.step')}</th>
                <th scope="col">{t('farmer.prediction.value')}</th>
                <th scope="col">{t('farmer.prediction.unit')}</th>
                <th scope="col">{t('farmer.prediction.basis')}</th>
              </tr>
            </thead>
            <tbody>
              {cropName && (
                <tr>
                  <th scope="row">{t('farmer.prediction.crop')}</th>
                  <td>{cropName}</td>
                  <td>-</td>
                  <td>{t('farmer.prediction.farmCropBasis')}</td>
                </tr>
              )}
              {fixed2(area) !== null && (
                <tr>
                  <th scope="row">{t('farmer.prediction.area')}</th>
                  <td>{fixed2(area)}</td>
                  <td>{t('farmer.prediction.ha')}</td>
                  <td>{t('farmer.prediction.registeredFarmBasis')}</td>
                </tr>
              )}
              {fixed2(yieldValue) !== null && (
                <tr>
                  <th scope="row">{t('farmer.prediction.yield')}</th>
                  <td>{fixed2(yieldValue)}</td>
                  <td>{t('farmer.prediction.tonsPerHa')}</td>
                  <td>{t('farmer.prediction.yieldBasis')}</td>
                </tr>
              )}
              {fixed2(residueRatio) !== null && (
                <tr>
                  <th scope="row">{t('farmer.prediction.residueRatio')}</th>
                  <td>{fixed2(residueRatio)}</td>
                  <td>{t('farmer.prediction.residueRatioUnit')}</td>
                  <td>{t('farmer.prediction.assumptionBasis')}</td>
                </tr>
              )}
              {fixed2(recoveryFactor) !== null && (
                <tr>
                  <th scope="row">{t('farmer.prediction.recoveryFactor')}</th>
                  <td>{fixed2(recoveryFactor)}</td>
                  <td>{t('farmer.prediction.recoveryFactorUnit')}</td>
                  <td>{t('farmer.prediction.assumptionBasis')}</td>
                </tr>
              )}
              {fixed2(biomassQuantity) !== null && (
                <tr>
                  <th scope="row">{t('farmer.prediction.biomass')}</th>
                  <td><strong>{fixed2(biomassQuantity)}</strong></td>
                  <td>{t('farmer.prediction.tons')}</td>
                  <td>{t('farmer.prediction.formulaBasis')}</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        {missingFormulaFactor && (
          <p className="fe05-small-note">{t('farmer.prediction.formulaInWords')}</p>
        )}
      </section>

      <section className="fe05-panel" aria-labelledby="fe05-range-heading">
        <h3 id="fe05-range-heading">{t('farmer.prediction.rangeHeading')}</h3>
        {uncertainty?.lower != null && uncertainty?.upper != null ? (
          <>
            <p className="fe05-range">
              {t('farmer.prediction.rangeLabel')}: {fixed2(uncertainty.lower)}–{fixed2(uncertainty.upper)} {t('farmer.prediction.tons')}
            </p>
            <Notice kind="info">{t('farmer.prediction.rangeNote')}</Notice>
          </>
        ) : (
          <Notice kind="info">{t('farmer.prediction.noRange')}</Notice>
        )}
      </section>

      <section className="fe05-panel" aria-labelledby="fe05-inputs-heading">
        <h3 id="fe05-inputs-heading">{t('farmer.prediction.inputsHeading')}</h3>
        {inputs ? (
          <div className="table-wrap">
            <table className="fe05-table">
              <caption>{t('farmer.prediction.inputsCaption')}</caption>
              <thead>
                <tr>
                  <th scope="col">{t('farmer.prediction.input')}</th>
                  <th scope="col">{t('farmer.prediction.value')}</th>
                  <th scope="col">{t('farmer.prediction.source')}</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th scope="row">{t('farmer.prediction.temperature')}</th>
                  <td>{fixed2(inputs.temperature_c)} °C</td>
                  <td>{inputs.source === 'district_normal'
                    ? t('farmer.prediction.districtNormal')
                    : inputs.source === 'default_fallback'
                      ? t('farmer.prediction.defaultFallback')
                      : t('farmer.prediction.notAvailable')}</td>
                </tr>
                <tr>
                  <th scope="row">{t('farmer.prediction.rainfall')}</th>
                  <td>{fixed2(inputs.rainfall_mm)} mm</td>
                  <td>{inputs.source === 'district_normal'
                    ? t('farmer.prediction.districtNormal')
                    : inputs.source === 'default_fallback'
                      ? t('farmer.prediction.defaultFallback')
                      : t('farmer.prediction.notAvailable')}</td>
                </tr>
              </tbody>
            </table>
          </div>
        ) : (
          <Notice kind="info">{t('farmer.prediction.noInputs')}</Notice>
        )}
        {inputs && (
          <p className="fe05-small-note">{t('farmer.prediction.temperatureNote')}</p>
        )}
      </section>

      <section className="fe05-panel fe05-basis" aria-labelledby="fe05-basis-heading">
        <h3 id="fe05-basis-heading">{t('farmer.prediction.assumptionsHeading')}</h3>
        <div className="table-wrap">
          <table className="fe05-table">
            <thead>
              <tr>
                <th scope="col">{t('farmer.prediction.assumptionParameter')}</th>
                <th scope="col">{t('farmer.prediction.value')}</th>
                <th scope="col">{t('farmer.prediction.unit')}</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">{t('farmer.prediction.residueRatio')}</th>
                <td>{fixed2(residueRatio) ?? '-'}</td>
                <td>{t('farmer.prediction.residueRatioUnit')}</td>
              </tr>
              <tr>
                <th scope="row">{t('farmer.prediction.recoveryFactor')}</th>
                <td>{fixed2(recoveryFactor) ?? '-'}</td>
                <td>{t('farmer.prediction.recoveryFactorUnit')}</td>
              </tr>
              <tr>
                <th scope="row">{t('farmer.prediction.availabilityWindowLabel')}</th>
                <td>45</td>
                <td>{t('farmer.prediction.daysUnit')}</td>
              </tr>
              <tr>
                <th scope="row">{t('farmer.prediction.freightAssumptionLabel')}</th>
                <td>5.00</td>
                <td>{t('farmer.prediction.freightUnit')}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <ol>
          <li>{t('farmer.prediction.basisYield')}</li>
          <li>{t('farmer.prediction.basisWeather')}</li>
          <li>{t('farmer.prediction.basisFormula')}</li>
          <li>{t('farmer.prediction.basisRecentError')}</li>
          <li>{t('farmer.prediction.basisRange')}</li>
          <li>{t('farmer.prediction.basisDataEnd')}</li>
        </ol>
      </section>
    </div>
  );
}
