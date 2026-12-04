import React, { useEffect, useMemo, useRef } from 'react';
import 'leaflet/dist/leaflet.css';
import { MapContainer, TileLayer, Marker, Popup, Circle, useMap } from 'react-leaflet';
import L from 'leaflet';
import { useTranslation } from 'react-i18next';

function hasValidCoords(item) {
  if (!item) return false;
  const { latitude, longitude } = item;
  if (latitude === null || latitude === undefined || latitude === '') return false;
  if (longitude === null || longitude === undefined || longitude === '') return false;
  const lat = Number(latitude);
  const lon = Number(longitude);
  return Number.isFinite(lat) && Number.isFinite(lon) && lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180;
}

function prefersReducedMotion() {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

function ChangeView({ centerLat, centerLon, zoom }) {
  const map = useMap();
  useEffect(() => {
    if (Number.isFinite(centerLat) && Number.isFinite(centerLon)) {
      map.setView([centerLat, centerLon], zoom || 10, { animate: !prefersReducedMotion() });
    }
  }, [centerLat, centerLon, zoom, map]);
  return null;
}

function PanToSelected({ selectedLat, selectedLon }) {
  const map = useMap();
  useEffect(() => {
    if (Number.isFinite(selectedLat) && Number.isFinite(selectedLon)) {
      map.panTo([selectedLat, selectedLon], { animate: !prefersReducedMotion() });
    }
  }, [selectedLat, selectedLon, map]);
  return null;
}

function createPrimaryIcon(symbolText) {
  return L.divIcon({
    className: 'fe07-marker-wrapper',
    html: `<span class="fe07-marker fe07-marker--primary" aria-hidden="true">${symbolText}</span>`,
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -16],
  });
}

function createNumberedIcon(indexNumber, isSelected) {
  const selectedClass = isSelected ? ' fe07-marker--selected' : '';
  const size = isSelected ? 40 : 30;
  const half = size / 2;
  return L.divIcon({
    className: 'fe07-marker-wrapper',
    html: `<span class="fe07-marker fe07-marker--result${selectedClass}" aria-hidden="true">${indexNumber}</span>`,
    iconSize: [size, size],
    iconAnchor: [half, half],
    popupAnchor: [0, -half],
  });
}

function AccessibleMarker({
  position,
  icon,
  accessibleLabel,
  isSelected = false,
  onActivate,
  children,
}) {
  const markerRef = useRef(null);

  useEffect(() => {
    const marker = markerRef.current;
    const el = marker?.getElement?.();
    if (!el) return undefined;

    el.setAttribute('aria-label', accessibleLabel);
    if (onActivate) {
      el.setAttribute('role', 'button');
      el.setAttribute('aria-pressed', isSelected ? 'true' : 'false');
    } else {
      el.removeAttribute('aria-pressed');
    }

    const handleKeyDown = (event) => {
      if (!onActivate) return;
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        onActivate();
      }
    };

    el.addEventListener('keydown', handleKeyDown);
    return () => {
      el.removeEventListener('keydown', handleKeyDown);
    };
  }, [accessibleLabel, isSelected, onActivate, icon]);

  return (
    <Marker
      ref={markerRef}
      position={position}
      icon={icon}
      keyboard={true}
      title={accessibleLabel}
      alt={accessibleLabel}
      eventHandlers={onActivate ? { click: () => onActivate() } : undefined}
    >
      {children}
    </Marker>
  );
}

export default function BiomassMap({
  center = [30.9002, 75.8572],
  zoom = 10,
  farms = [],
  buyers = [],
  selectedFarm = null,
  selectedBuyer = null,
  radiusKm = null,
  height = '420px',
  selectedId = null,
  onSelect = null,
}) {
  const { t } = useTranslation();

  const isBuyerMode = Boolean(selectedBuyer && !selectedFarm);
  const primaryFarm = !isBuyerMode
    ? (selectedFarm && hasValidCoords(selectedFarm) ? selectedFarm : farms.find(hasValidCoords) || null)
    : null;
  const primaryBuyer = isBuyerMode && hasValidCoords(selectedBuyer) ? selectedBuyer : null;

  const resultSourceList = isBuyerMode ? farms : buyers;
  const validResults = useMemo(
    () => (Array.isArray(resultSourceList) ? resultSourceList.filter(hasValidCoords) : []),
    [resultSourceList]
  );
  const missingCoordsCount = Array.isArray(resultSourceList)
    ? resultSourceList.length - validResults.length
    : 0;

  const selectedEntryIndex = useMemo(
    () => (selectedId != null ? validResults.findIndex((item) => item.id === selectedId) : -1),
    [validResults, selectedId]
  );
  const selectedEntry = selectedEntryIndex >= 0 ? validResults[selectedEntryIndex] : null;

  const mapCenter = useMemo(() => {
    if (primaryFarm) return [Number(primaryFarm.latitude), Number(primaryFarm.longitude)];
    if (primaryBuyer) return [Number(primaryBuyer.latitude), Number(primaryBuyer.longitude)];
    return Array.isArray(center) && center.length === 2 ? center : [30.9002, 75.8572];
  }, [primaryFarm, primaryBuyer, center]);

  const farmIcon = useMemo(() => createPrimaryIcon(t('map.symbolFarm')), [t]);
  const facilityIcon = useMemo(() => createPrimaryIcon(t('map.symbolFacility')), [t]);

  const selectionAnnouncement = useMemo(() => {
    if (!selectedEntry) return '';
    const idx = selectedEntryIndex + 1;
    const name = selectedEntry.company_name || selectedEntry.district || t('map.unknownFacility');
    if (selectedEntry.distance_km != null && Number.isFinite(Number(selectedEntry.distance_km))) {
      return t('map.selectedAnnouncementWithDistance', {
        index: idx,
        name,
        distance: Number(selectedEntry.distance_km).toFixed(1),
      });
    }
    return t('map.selectedAnnouncement', { index: idx, name });
  }, [selectedEntry, selectedEntryIndex, t]);

  return (
    <div className="fe07-map-container">
      <div className="fe07-map-frame" style={{ height }}>
        <MapContainer
          center={mapCenter}
          zoom={zoom}
          scrollWheelZoom={false}
          style={{ height: '100%', width: '100%' }}
        >
          <ChangeView centerLat={mapCenter[0]} centerLon={mapCenter[1]} zoom={zoom} />
          <PanToSelected
            selectedLat={selectedEntry ? Number(selectedEntry.latitude) : NaN}
            selectedLon={selectedEntry ? Number(selectedEntry.longitude) : NaN}
          />

          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          {radiusKm && primaryFarm && (
            <Circle
              center={[Number(primaryFarm.latitude), Number(primaryFarm.longitude)]}
              radius={radiusKm * 1000}
              pathOptions={{
                color: '#0F3B6C',
                fillColor: '#0F3B6C',
                fillOpacity: 0.06,
                weight: 2,
                dashArray: '6, 6',
              }}
            />
          )}

          {radiusKm && primaryBuyer && (
            <Circle
              center={[Number(primaryBuyer.latitude), Number(primaryBuyer.longitude)]}
              radius={radiusKm * 1000}
              pathOptions={{
                color: '#0F3B6C',
                fillColor: '#0F3B6C',
                fillOpacity: 0.06,
                weight: 2,
                dashArray: '6, 6',
              }}
            />
          )}

          {primaryFarm && (
            <AccessibleMarker
              key={`primary-farm-${primaryFarm.id ?? 'selected'}`}
              position={[Number(primaryFarm.latitude), Number(primaryFarm.longitude)]}
              icon={farmIcon}
              accessibleLabel={t('map.primaryFarmAria', { name: primaryFarm.farm_name || '' })}
            >
              <Popup>
                <div className="fe07-popup">
                  <strong className="fe07-popup__title">{primaryFarm.farm_name}</strong>
                  <div className="fe07-popup__meta">
                    {primaryFarm.district}, {primaryFarm.state}
                  </div>
                  <div className="fe07-popup__meta">
                    <strong>{t('areaLabel')}</strong> {primaryFarm.area} ha
                  </div>
                  {Array.isArray(primaryFarm.farm_crops) && primaryFarm.farm_crops.length > 0 && (
                    <div className="fe07-popup__crops">
                      {t('crops')}{' '}
                      {primaryFarm.farm_crops
                        .map((c) => c.crop?.crop_name || `#${c.crop_id}`)
                        .join(', ')}
                    </div>
                  )}
                </div>
              </Popup>
            </AccessibleMarker>
          )}

          {primaryBuyer && (
            <AccessibleMarker
              key={`primary-buyer-${primaryBuyer.id ?? 'selected'}`}
              position={[Number(primaryBuyer.latitude), Number(primaryBuyer.longitude)]}
              icon={facilityIcon}
              accessibleLabel={t('map.primaryFacilityAria', { name: primaryBuyer.company_name || '' })}
            >
              <Popup>
                <div className="fe07-popup">
                  <strong className="fe07-popup__title">{primaryBuyer.company_name}</strong>
                  <div className="fe07-popup__meta">
                    {primaryBuyer.contact_information || t('noContact')}
                  </div>
                </div>
              </Popup>
            </AccessibleMarker>
          )}

          {validResults.map((item, idx) => {
            const indexNumber = idx + 1;
            const isSelected = selectedId != null && item.id === selectedId;
            const name = item.company_name || item.district || t('map.unknownFacility');
            const distText =
              item.distance_km != null && Number.isFinite(Number(item.distance_km))
                ? `${Number(item.distance_km).toFixed(1)} km`
                : null;
            const label = distText
              ? t('map.markerAriaLabelWithDistance', { index: indexNumber, name, distance: distText })
              : t('map.markerAriaLabel', { index: indexNumber, name });

            return (
              <AccessibleMarker
                key={`result-${item.id ?? idx}`}
                position={[Number(item.latitude), Number(item.longitude)]}
                icon={createNumberedIcon(indexNumber, isSelected)}
                accessibleLabel={label}
                isSelected={isSelected}
                onActivate={onSelect ? () => onSelect(item.id) : undefined}
              >
                <Popup>
                  <div className="fe07-popup">
                    <strong className="fe07-popup__title">
                      {indexNumber}. {name}
                    </strong>
                    {distText && <div className="fe07-popup__meta">{t('distance')} {distText}</div>}
                    {!isBuyerMode && (
                      <div className="fe07-popup__meta">
                        {item.contact_information || t('noContact')}
                      </div>
                    )}
                  </div>
                </Popup>
              </AccessibleMarker>
            );
          })}
        </MapContainer>
      </div>

      {missingCoordsCount > 0 && (
        <p className="fe05-small-note">
          {t('map.missingPositionCount', { count: missingCoordsCount })}
        </p>
      )}
      <p className="fe07-sr-only" role="status" aria-live="polite">
        {selectionAnnouncement}
      </p>
    </div>
  );
}
