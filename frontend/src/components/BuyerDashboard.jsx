import React, { useState, useEffect, useCallback } from 'react';
import { useLocation } from 'react-router-dom';
import { api } from '../services/api';
import BiomassMap from './BiomassMap';
import NearbyFarmsTable from './NearbyFarmsTable';
import MapLegend from './MapLegend';
import Notice from './Notice';
import DialogFrame from './DialogFrame';
import {
  Plus,
  TrendingUp,
  MapPin,
  DollarSign,
  Building,
  Layers,
  RefreshCw,
  CalendarClock,
  Check,
} from 'lucide-react';
import { Chart as ChartJS, ArcElement, Tooltip, Legend } from 'chart.js';
import { Doughnut } from 'react-chartjs-2';
import { useTranslation } from 'react-i18next';

ChartJS.register(ArcElement, Tooltip, Legend);

function getDefaultDemandWindow() {
  const now = Date.now();
  return {
    start: new Date(now).toISOString().split('T')[0],
    end: new Date(now + 60 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
  };
}

function createInitialDemandState() {
  const { start, end } = getDefaultDemandWindow();
  return {
    biomass_type: 'Rice (Paddy)',
    required_quantity: 500.0,
    procurement_start: start,
    procurement_end: end,
    offered_price: 3100.0,
  };
}

function getBuyerView(pathname) {
  if (pathname.includes('/demands')) return 'demands';
  if (pathname.includes('/slots')) return 'slots';
  if (pathname.includes('/farms')) return 'farms';
  if (pathname.includes('/gis')) return 'gis';
  if (pathname.includes('/analytics')) return 'analytics';
  return 'overview';
}

export default function BuyerDashboard() {
  const { t } = useTranslation();
  const location = useLocation();
  const activeView = getBuyerView(location.pathname);

  const [profile, setProfile] = useState(null);
  const [demands, setDemands] = useState([]);
  const [crops, setCrops] = useState([]);
  const [nearbyFarms, setNearbyFarms] = useState([]);
  const [incomingApps, setIncomingApps] = useState([]);
  const [slots, setSlots] = useState([]);
  const [radiusKm, setRadiusKm] = useState(50);
  const [loading, setLoading] = useState(true);
  const [nearbyLoading, setNearbyLoading] = useState(false);
  const [nearbyError, setNearbyError] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [statusMessage, setStatusMessage] = useState(null);
  const [selectedFarmId, setSelectedFarmId] = useState(null);

  const [showProfileModal, setShowProfileModal] = useState(false);
  const [profileError, setProfileError] = useState(null);
  const [profileForm, setProfileForm] = useState({
    company_name: '',
    latitude: 30.9100,
    longitude: 75.8700,
    contact_information: '',
  });

  const [showDemandModal, setShowDemandModal] = useState(false);
  const [submittingDemand, setSubmittingDemand] = useState(false);
  const [demandError, setDemandError] = useState(null);
  const [newDemand, setNewDemand] = useState(createInitialDemandState);

  const [slotForm, setSlotForm] = useState(() => ({
    demand_id: '',
    farm_id: '',
    slot_date: getDefaultDemandWindow().start,
    time_window: '09:00 AM - 12:00 PM',
    quantity_tonnes: 10,
    location_note: '',
  }));
  const [slotError, setSlotError] = useState(null);
  const [savingSlot, setSavingSlot] = useState(false);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    setNearbyError(null);
    try {
      const [cropsRes, myDemandsRes, appsRes, slotsRes] = await Promise.all([
        api.getCrops(),
        api.getMyDemands().catch(() => []),
        api.getIncomingRequests().catch(() => []),
        api.getProcurementSlots().catch(() => []),
      ]);
      setCrops(cropsRes);
      setDemands(myDemandsRes);
      setIncomingApps(Array.isArray(appsRes) ? appsRes : []);
      setSlots(Array.isArray(slotsRes) ? slotsRes : []);

      try {
        const myProfile = await api.getMyBuyerProfile();
        if (!myProfile) {
          setProfile(null);
          setNearbyFarms([]);
          setShowProfileModal(true);
        } else {
          setProfile(myProfile);
          setProfileForm({
            company_name: myProfile.company_name,
            latitude: myProfile.latitude,
            longitude: myProfile.longitude,
            contact_information: myProfile.contact_information || '',
          });

          setNearbyLoading(true);
          try {
            const farmsGis = await api.getNearbyFarms(myProfile.id, radiusKm);
            setNearbyFarms(
              farmsGis.map((item) => ({
                ...item.farm,
                distance_km: item.distance_km,
                farmer_name: item.farmer_name,
                farmer_contact: item.farmer_contact,
              }))
            );
          } catch {
            setNearbyFarms([]);
            setNearbyError(t('buyer.nearby.error'));
          } finally {
            setNearbyLoading(false);
          }
        }
      } catch {
        setProfile(null);
        setNearbyFarms([]);
        setShowProfileModal(true);
      }
    } catch (err) {
      setLoadError(err.message || t('buyer.loadError'));
    } finally {
      setLoading(false);
    }
  }, [radiusKm, t]);

  useEffect(() => {
    let active = true;
    async function init() {
      if (active) await fetchData();
    }
    init();
    return () => {
      active = false;
    };
  }, [fetchData]);

  const handleRadiusChange = async (newRadius) => {
    setRadiusKm(newRadius);
    setSelectedFarmId(null);
    if (profile) {
      setNearbyLoading(true);
      setNearbyError(null);
      try {
        const farmsGis = await api.getNearbyFarms(profile.id, newRadius);
        setNearbyFarms(
          farmsGis.map((item) => ({
            ...item.farm,
            distance_km: item.distance_km,
            farmer_name: item.farmer_name,
            farmer_contact: item.farmer_contact,
          }))
        );
      } catch {
        setNearbyError(t('buyer.nearby.error'));
      } finally {
        setNearbyLoading(false);
      }
    }
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setProfileError(null);
    try {
      let saved;
      const payload = {
        company_name: profileForm.company_name,
        latitude: parseFloat(profileForm.latitude),
        longitude: parseFloat(profileForm.longitude),
        contact_information: profileForm.contact_information,
      };
      if (profile) {
        saved = await api.updateBuyerProfile(profile.id, payload);
      } else {
        saved = await api.createBuyerProfile(payload);
      }
      setProfile(saved);
      setShowProfileModal(false);
      setStatusMessage(t('buyer.profile.saved'));
      await fetchData();
    } catch (err) {
      setProfileError(`${t('buyer.profile.saveFailed')}: ${err.message}`);
    }
  };

  const handleCreateDemand = async (e) => {
    e.preventDefault();
    setSubmittingDemand(true);
    setDemandError(null);
    try {
      await api.createDemand({
        biomass_type: newDemand.biomass_type,
        required_quantity: parseFloat(newDemand.required_quantity),
        procurement_start: newDemand.procurement_start,
        procurement_end: newDemand.procurement_end,
        offered_price: parseFloat(newDemand.offered_price),
      });
      setShowDemandModal(false);
      setStatusMessage(t('buyer.demand.created'));
      await fetchData();
    } catch (err) {
      setDemandError(`${t('buyer.demand.createFailed')}: ${err.message}`);
    } finally {
      setSubmittingDemand(false);
    }
  };

  const handleAcceptApplication = async (appId) => {
    try {
      await api.acceptApplication(appId);
      setStatusMessage(t('buyer.requests.acceptedSuccess'));
      await fetchData();
    } catch (err) {
      setLoadError(err.message || t('buyer.requests.actionFailed'));
    }
  };

  const handleRejectApplication = async (appId) => {
    try {
      await api.rejectApplication(appId);
      setStatusMessage(t('buyer.requests.rejectedSuccess'));
      await fetchData();
    } catch (err) {
      setLoadError(err.message || t('buyer.requests.actionFailed'));
    }
  };

  const handleCreateSlot = async (e) => {
    e.preventDefault();
    setSlotError(null);
    setSavingSlot(true);
    try {
      await api.createProcurementSlot({
        demand_id: slotForm.demand_id ? parseInt(slotForm.demand_id, 10) : null,
        farm_id: slotForm.farm_id ? parseInt(slotForm.farm_id, 10) : null,
        slot_date: slotForm.slot_date,
        time_window: slotForm.time_window,
        quantity_tonnes: parseFloat(slotForm.quantity_tonnes),
        location_note: slotForm.location_note.trim() || null,
      });
      setStatusMessage(t('buyer.slots.createdSuccess'));
      await fetchData();
    } catch (err) {
      setSlotError(err.message || t('buyer.slots.createFailed'));
    } finally {
      setSavingSlot(false);
    }
  };

  const handleConfirmSlot = async (slotId) => {
    try {
      await api.confirmProcurementSlot(slotId);
      setStatusMessage(t('buyer.slots.confirmedSuccess'));
      await fetchData();
    } catch (err) {
      setSlotError(err.message || t('buyer.slots.createFailed'));
    }
  };

  const statusLabel = (st) => {
    if (st === 'accepted') return t('common.status.accepted');
    if (st === 'rejected') return t('common.status.rejected');
    if (st === 'confirmed') return t('common.status.confirmed');
    if (st === 'booked') return t('common.status.booked');
    if (st === 'available') return t('common.status.available');
    return t('common.status.pending');
  };

  const totalDemandedQty = demands.reduce((acc, d) => acc + d.required_quantity, 0);
  const totalBudget = demands.reduce(
    (acc, d) => acc + d.required_quantity * d.offered_price,
    0
  );

  const biomassDemandMap = demands.reduce((acc, d) => {
    acc[d.biomass_type] = (acc[d.biomass_type] || 0) + d.required_quantity;
    return acc;
  }, {});
  const demandEntries = Object.entries(biomassDemandMap);

  const doughnutData =
    demandEntries.length > 0
      ? {
          labels: demandEntries.map(([label]) => label),
          datasets: [
            {
              data: demandEntries.map(([, qty]) => qty),
              backgroundColor: [
                '#0F3B6C',
                '#1E7B34',
                '#E07B1A',
                '#4A5568',
                '#0A2A4E',
              ],
              borderColor: '#FFFFFF',
              borderWidth: 1,
            },
          ],
        }
      : null;

  return (
    <div className="fe05-dashboard">
      {loading && <Notice kind="info">{t('buyer.loading')}</Notice>}
      {loadError && <Notice kind="error">{loadError}</Notice>}
      {statusMessage && <Notice kind="success">{statusMessage}</Notice>}

      <section className="fe05-dashboard-header" aria-labelledby="fe06-dashboard-heading">
        <div>
          <h1 id="fe06-dashboard-heading">{t('buyerDashboard')}</h1>
          <p>
            {profile
              ? t('buyer.header.managing', { company: profile.company_name })
              : t('buyer.header.setupPrompt')}
          </p>
        </div>

        <div className="fe06-header-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              setProfileError(null);
              setShowProfileModal(true);
            }}
          >
            <Building size={16} aria-hidden="true" />
            <span>{profile ? t('editProfile') : t('setupProfile')}</span>
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              setDemandError(null);
              setShowDemandModal(true);
            }}
          >
            <Plus size={18} aria-hidden="true" />
            <span>{t('postDemand')}</span>
          </button>
        </div>
      </section>

      {activeView === 'overview' && (
        <>
          <section className="fe05-summary-grid" aria-label={t('buyer.summaryHeading')}>
            <div className="fe05-summary-card">
              <Layers size={20} aria-hidden="true" />
              <div>
                <strong>{demands.length}</strong>
                <span>{t('activeDemands')}</span>
              </div>
            </div>
            <div className="fe05-summary-card">
              <TrendingUp size={20} aria-hidden="true" />
              <div>
                <strong>{totalDemandedQty.toFixed(2)} t</strong>
                <span>{t('totalVolume')}</span>
              </div>
            </div>
            <div className="fe05-summary-card">
              <MapPin size={20} aria-hidden="true" />
              <div>
                <strong>{nearbyFarms.length}</strong>
                <span>{t('farmsInRadius', { radius: radiusKm })}</span>
              </div>
            </div>
            <div className="fe05-summary-card">
              <DollarSign size={20} aria-hidden="true" />
              <div>
                <strong>₹{totalBudget.toFixed(2)}</strong>
                <span>{t('budget')}</span>
              </div>
            </div>
          </section>

          <section className="fe05-section" aria-labelledby="fe06-profile-heading">
            <div className="fe05-section-header">
              <h2 id="fe06-profile-heading">{t('buyer.profile.heading')}</h2>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setProfileError(null);
                  setShowProfileModal(true);
                }}
              >
                <Building size={16} aria-hidden="true" />
                <span>{profile ? t('editProfile') : t('setupProfile')}</span>
              </button>
            </div>
            {profile ? (
              <div className="table-wrap">
                <table className="fe05-table fe06-profile-table">
                  <caption>{t('buyer.profile.caption')}</caption>
                  <tbody>
                    <tr>
                      <th scope="row">{t('companyName')}</th>
                      <td>{profile.company_name}</td>
                    </tr>
                    <tr>
                      <th scope="row">{t('buyer.profile.coordinates')}</th>
                      <td>
                        {Number(profile.latitude).toFixed(4)},{' '}
                        {Number(profile.longitude).toFixed(4)}
                      </td>
                    </tr>
                    <tr>
                      <th scope="row">{t('contact')}</th>
                      <td>{profile.contact_information || t('noContact')}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            ) : (
              <Notice kind="info">{t('buyer.profile.empty')}</Notice>
            )}
          </section>
        </>
      )}

      {activeView === 'demands' && (
        <>
          <section id="section-demands" className="fe05-section" aria-labelledby="fe06-demands-heading">
            <div className="fe05-section-header">
              <h2 id="fe06-demands-heading">{t('requirements')}</h2>
              <div className="fe06-header-actions">
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => {
                    setDemandError(null);
                    setShowDemandModal(true);
                  }}
                >
                  <Plus size={16} aria-hidden="true" />
                  <span>{t('postDemand')}</span>
                </button>
                <button type="button" className="btn btn-secondary" onClick={fetchData}>
                  <RefreshCw size={16} aria-hidden="true" />
                  <span>{t('refresh')}</span>
                </button>
              </div>
            </div>

            {demands.length === 0 ? (
              <div className="fe05-empty">
                <p>{t('noDemands')}</p>
                <p>{t('buyerDescText')}</p>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => {
                    setDemandError(null);
                    setShowDemandModal(true);
                  }}
                >
                  <Plus size={16} aria-hidden="true" />
                  <span>{t('createDemand')}</span>
                </button>
              </div>
            ) : (
              <div className="table-wrap">
                <table className="fe05-table">
                  <caption>{t('buyer.demand.caption')}</caption>
                  <thead>
                    <tr>
                      <th scope="col">{t('biomass')}</th>
                      <th scope="col">{t('quantity')}</th>
                      <th scope="col">{t('price')}</th>
                      <th scope="col">{t('timeline')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {demands.map((d) => (
                      <tr key={d.id}>
                        <th scope="row">{d.biomass_type}</th>
                        <td>{Number(d.required_quantity).toFixed(2)} t</td>
                        <td>₹{Number(d.offered_price).toFixed(2)} /t</td>
                        <td>
                          {d.procurement_start} – {d.procurement_end}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="fe05-section" aria-labelledby="fe06-incoming-apps-heading">
            <h2 id="fe06-incoming-apps-heading">{t('buyer.requests.incomingHeading')}</h2>
            {incomingApps.length === 0 ? (
              <Notice kind="info">{t('buyer.requests.noneIncoming')}</Notice>
            ) : (
              <div className="table-wrap">
                <table className="fe05-table">
                  <caption>{t('buyer.requests.incomingCaption')}</caption>
                  <thead>
                    <tr>
                      <th scope="col">{t('buyer.nearby.farmerName')}</th>
                      <th scope="col">{t('buyer.nearby.farmName')}</th>
                      <th scope="col">{t('district')}</th>
                      <th scope="col">{t('buyer.nearby.crop')}</th>
                      <th scope="col">{t('farmer.requests.offeredQty')}</th>
                      <th scope="col">{t('buyer.nearby.contact')}</th>
                      <th scope="col">{t('farmer.portfolio.status')}</th>
                      <th scope="col">{t('farmer.portfolio.actions')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {incomingApps.map((app) => (
                      <tr key={app.id}>
                        <th scope="row">{app.farmer_name || t('buyer.notAvailable')}</th>
                        <td>{app.farm_name || t('buyer.notAvailable')}</td>
                        <td>
                          {app.district}, {app.state}
                        </td>
                        <td>{app.crop_name || app.biomass_type || t('buyer.notAvailable')}</td>
                        <td>{Number(app.offered_quantity).toFixed(2)} t</td>
                        <td>{app.farmer_contact || t('buyer.notAvailable')}</td>
                        <td>
                          <span className={`status-badge status-badge--${app.status}`}>
                            {statusLabel(app.status)}
                          </span>
                        </td>
                        <td>
                          {app.status === 'pending' ? (
                            <div className="fe05-confirm-actions">
                              <button
                                type="button"
                                className="btn btn-green btn-sm"
                                onClick={() => handleAcceptApplication(app.id)}
                              >
                                <Check size={14} aria-hidden="true" />
                                <span>{t('buyer.requests.acceptOrder')}</span>
                              </button>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={() => handleRejectApplication(app.id)}
                              >
                                {t('buyer.requests.rejectOrder')}
                              </button>
                            </div>
                          ) : (
                            <span>{statusLabel(app.status)}</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      {activeView === 'slots' && (
        <section className="fe05-section" aria-labelledby="fe06-slots-heading">
          <h2 id="fe06-slots-heading">{t('buyer.slots.heading')}</h2>
          {slotError && <Notice kind="error">{slotError}</Notice>}
          {!profile ? (
            <Notice kind="info">{t('buyer.profile.empty')}</Notice>
          ) : (
            <form onSubmit={handleCreateSlot} className="fe05-panel">
              <h3>{t('buyer.slots.bookFormHeading')}</h3>
              <div className="fe05-form-grid">
                <div className="form-group">
                  <label className="form-label" htmlFor="buyer-slot-demand">
                    {t('buyer.slots.linkedRequest')}
                  </label>
                  <select
                    id="buyer-slot-demand"
                    className="form-control"
                    value={slotForm.demand_id}
                    onChange={(e) => setSlotForm({ ...slotForm, demand_id: e.target.value })}
                  >
                    <option value="">{t('buyer.slots.optionalAny')}</option>
                    {demands.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.biomass_type} ({d.required_quantity} t)
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="buyer-slot-farm">
                    {t('buyer.slots.assignFarm')}
                  </label>
                  <select
                    id="buyer-slot-farm"
                    className="form-control"
                    value={slotForm.farm_id}
                    onChange={(e) => setSlotForm({ ...slotForm, farm_id: e.target.value })}
                  >
                    <option value="">{t('buyer.slots.openSlotOption')}</option>
                    {nearbyFarms.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.farmer_name || f.farm_name} — {f.district}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="buyer-slot-date">
                    {t('farmer.slots.date')}
                  </label>
                  <input
                    id="buyer-slot-date"
                    type="date"
                    className="form-control"
                    value={slotForm.slot_date}
                    onChange={(e) => setSlotForm({ ...slotForm, slot_date: e.target.value })}
                    required
                  />
                </div>
              </div>
              <div className="fe05-form-grid">
                <div className="form-group">
                  <label className="form-label" htmlFor="buyer-slot-window">
                    {t('farmer.slots.timeWindow')}
                  </label>
                  <select
                    id="buyer-slot-window"
                    className="form-control"
                    value={slotForm.time_window}
                    onChange={(e) => setSlotForm({ ...slotForm, time_window: e.target.value })}
                  >
                    <option value="09:00 AM - 12:00 PM">09:00 AM - 12:00 PM</option>
                    <option value="12:00 PM - 03:00 PM">12:00 PM - 03:00 PM</option>
                    <option value="03:00 PM - 06:00 PM">03:00 PM - 06:00 PM</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="buyer-slot-qty">
                    {t('farmer.slots.quantity')}
                  </label>
                  <input
                    id="buyer-slot-qty"
                    type="number"
                    step="0.5"
                    min="0.5"
                    className="form-control"
                    value={slotForm.quantity_tonnes}
                    onChange={(e) =>
                      setSlotForm({ ...slotForm, quantity_tonnes: e.target.value })
                    }
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="buyer-slot-note">
                    {t('buyer.slots.locationNote')}
                  </label>
                  <input
                    id="buyer-slot-note"
                    type="text"
                    className="form-control"
                    value={slotForm.location_note}
                    onChange={(e) =>
                      setSlotForm({ ...slotForm, location_note: e.target.value })
                    }
                  />
                </div>
              </div>
              <button type="submit" className="btn btn-primary" disabled={savingSlot}>
                <CalendarClock size={16} aria-hidden="true" />
                <span>{t('buyer.slots.bookButton')}</span>
              </button>
            </form>
          )}

          <div className="fe05-panel">
            <h3>{t('buyer.slots.viewHeading')}</h3>
            {slots.length === 0 ? (
              <Notice kind="info">{t('buyer.slots.none')}</Notice>
            ) : (
              <div className="table-wrap">
                <table className="fe05-table">
                  <thead>
                    <tr>
                      <th scope="col">{t('farmer.slots.date')}</th>
                      <th scope="col">{t('farmer.slots.timeWindow')}</th>
                      <th scope="col">{t('buyer.nearby.farmerName')}</th>
                      <th scope="col">{t('buyer.nearby.farmName')}</th>
                      <th scope="col">{t('buyer.nearby.contact')}</th>
                      <th scope="col">{t('farmer.slots.quantity')}</th>
                      <th scope="col">{t('farmer.portfolio.status')}</th>
                      <th scope="col">{t('farmer.portfolio.actions')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {slots.map((s) => (
                      <tr key={s.id}>
                        <th scope="row">{s.slot_date}</th>
                        <td>{s.time_window}</td>
                        <td>{s.farmer_name || '-'}</td>
                        <td>
                          {s.farm_name
                            ? `${s.farm_name} (${s.farm_district || ''})`
                            : '-'}
                        </td>
                        <td>{s.farmer_contact || '-'}</td>
                        <td>{Number(s.quantity_tonnes).toFixed(2)} t</td>
                        <td>
                          <span className={`status-badge status-badge--${s.status}`}>
                            {statusLabel(s.status)}
                          </span>
                        </td>
                        <td>
                          {s.status === 'booked' ? (
                            <button
                              type="button"
                              className="btn btn-green btn-sm"
                              onClick={() => handleConfirmSlot(s.id)}
                            >
                              {t('buyer.slots.confirmButton')}
                            </button>
                          ) : (
                            <span>{statusLabel(s.status)}</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      )}

      {activeView === 'farms' && (
        <section id="section-matches" className="fe05-section" aria-labelledby="fe06-nearby-heading">
          <div className="fe05-section-header">
            <h2 id="fe06-nearby-heading">{t('buyer.nearby.heading', { radius: radiusKm })}</h2>
            <div className="fe05-field-inline">
              <label htmlFor="buyer-farms-radius">{t('radius')}</label>
              <select
                id="buyer-farms-radius"
                value={radiusKm}
                onChange={(e) => handleRadiusChange(parseFloat(e.target.value))}
              >
                <option value={10}>10 km</option>
                <option value={25}>25 km</option>
                <option value={50}>50 km</option>
                <option value={100}>100 km</option>
              </select>
            </div>
          </div>
          <NearbyFarmsTable
            farms={nearbyFarms}
            radiusKm={radiusKm}
            loading={nearbyLoading}
            error={nearbyError}
            selectedId={selectedFarmId}
            onSelect={setSelectedFarmId}
          />
        </section>
      )}

      {activeView === 'gis' && (
        <section id="section-gis" className="fe05-section" aria-labelledby="fe06-gis-heading">
          <div className="fe05-section-header">
            <h2 id="fe06-gis-heading">{t('geospatialNetwork')}</h2>
            <div className="fe05-field-inline">
              <label htmlFor="buyer-gis-radius">{t('radius')}</label>
              <select
                id="buyer-gis-radius"
                value={radiusKm}
                onChange={(e) => handleRadiusChange(parseFloat(e.target.value))}
              >
                <option value={10}>10 km</option>
                <option value={25}>25 km</option>
                <option value={50}>50 km</option>
                <option value={100}>100 km</option>
              </select>
            </div>
          </div>

          <BiomassMap
            center={
              profile ? [profile.latitude, profile.longitude] : [30.9100, 75.8700]
            }
            selectedBuyer={profile}
            buyers={profile ? [profile] : []}
            farms={[]}
            radiusKm={radiusKm}
            height="500px"
          />

          <MapLegend primaryRole="facility" radiusKm={radiusKm} />
          <p className="fe05-small-note">{t('buyer.gis.noFarmPositions')}</p>
        </section>
      )}

      {activeView === 'analytics' && (
        <section id="section-analytics" className="fe05-section" aria-labelledby="fe06-analytics-heading">
          <h2 id="fe06-analytics-heading">{t('demandAllocation')}</h2>
          {doughnutData ? (
            <div
              className="fe06-chart"
              role="img"
              aria-label={t('buyer.analytics.chartLabel')}
            >
              <Doughnut
                data={doughnutData}
                options={{
                  responsive: true,
                  maintainAspectRatio: false,
                  plugins: {
                    legend: {
                      position: 'bottom',
                      labels: {
                        color: '#1B2430',
                        font: { family: 'Noto Sans', size: 12 },
                      },
                    },
                  },
                }}
              />
            </div>
          ) : (
            <Notice kind="info">{t('buyer.analytics.empty')}</Notice>
          )}
        </section>
      )}

      {showProfileModal && (
        <DialogFrame
          labelledBy="fe06-profile-modal-heading"
          onClose={() => setShowProfileModal(false)}
          className="fe05-modal"
        >
          <h2 id="fe06-profile-modal-heading">
            {profile ? t('editProfile') : t('setupProfile')}
          </h2>
          <p>{t('buyer.profile.modalDescription')}</p>
          {profileError && <Notice kind="error">{profileError}</Notice>}

          <form onSubmit={handleSaveProfile}>
            <div className="form-group">
              <label className="form-label" htmlFor="buyer-company-name">
                {t('companyName')}
              </label>
              <input
                id="buyer-company-name"
                type="text"
                className="form-control"
                value={profileForm.company_name}
                onChange={(e) =>
                  setProfileForm({ ...profileForm, company_name: e.target.value })
                }
                required
              />
            </div>

            <div className="fe05-form-grid-two">
              <div className="form-group">
                <label className="form-label" htmlFor="buyer-plant-lat">
                  {t('plantLatitude')}
                </label>
                <input
                  id="buyer-plant-lat"
                  type="number"
                  step="0.0001"
                  className="form-control"
                  value={profileForm.latitude}
                  onChange={(e) =>
                    setProfileForm({ ...profileForm, latitude: e.target.value })
                  }
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="buyer-plant-lon">
                  {t('plantLongitude')}
                </label>
                <input
                  id="buyer-plant-lon"
                  type="number"
                  step="0.0001"
                  className="form-control"
                  value={profileForm.longitude}
                  onChange={(e) =>
                    setProfileForm({ ...profileForm, longitude: e.target.value })
                  }
                  required
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="buyer-contact">
                {t('contact')}
              </label>
              <input
                id="buyer-contact"
                type="text"
                className="form-control"
                value={profileForm.contact_information}
                onChange={(e) =>
                  setProfileForm({
                    ...profileForm,
                    contact_information: e.target.value,
                  })
                }
                required
              />
            </div>

            <div className="fe05-modal-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setShowProfileModal(false)}
              >
                {t('cancel')}
              </button>
              <button type="submit" className="btn btn-primary">
                {t('save')}
              </button>
            </div>
          </form>
        </DialogFrame>
      )}

      {showDemandModal && (
        <DialogFrame
          labelledBy="fe06-demand-modal-heading"
          onClose={() => setShowDemandModal(false)}
          className="fe05-modal"
        >
          <h2 id="fe06-demand-modal-heading">{t('postDemand')}</h2>
          <p>{t('buyer.demand.modalDescription')}</p>
          {demandError && <Notice kind="error">{demandError}</Notice>}

          <form onSubmit={handleCreateDemand}>
            <div className="form-group">
              <label className="form-label" htmlFor="buyer-biomass-type">
                {t('biomassType')}
              </label>
              <select
                id="buyer-biomass-type"
                className="form-control"
                value={newDemand.biomass_type}
                onChange={(e) =>
                  setNewDemand({ ...newDemand, biomass_type: e.target.value })
                }
              >
                {crops.map((c) => (
                  <option key={c.id} value={c.crop_name}>
                    {c.crop_name}
                  </option>
                ))}
              </select>
            </div>

            <div className="fe05-form-grid-two">
              <div className="form-group">
                <label className="form-label" htmlFor="buyer-required-qty">
                  {t('quantity')}
                </label>
                <input
                  id="buyer-required-qty"
                  type="number"
                  step="10"
                  className="form-control"
                  value={newDemand.required_quantity}
                  onChange={(e) =>
                    setNewDemand({
                      ...newDemand,
                      required_quantity: e.target.value,
                    })
                  }
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="buyer-offered-price">
                  {t('offeredPrice')}
                </label>
                <input
                  id="buyer-offered-price"
                  type="number"
                  step="50"
                  className="form-control"
                  value={newDemand.offered_price}
                  onChange={(e) =>
                    setNewDemand({
                      ...newDemand,
                      offered_price: e.target.value,
                    })
                  }
                  required
                />
              </div>
            </div>

            <div className="fe05-form-grid-two">
              <div className="form-group">
                <label className="form-label" htmlFor="buyer-start-date">
                  {t('startDate')}
                </label>
                <input
                  id="buyer-start-date"
                  type="date"
                  className="form-control"
                  value={newDemand.procurement_start}
                  onChange={(e) =>
                    setNewDemand({
                      ...newDemand,
                      procurement_start: e.target.value,
                    })
                  }
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="buyer-end-date">
                  {t('endDate')}
                </label>
                <input
                  id="buyer-end-date"
                  type="date"
                  className="form-control"
                  value={newDemand.procurement_end}
                  onChange={(e) =>
                    setNewDemand({
                      ...newDemand,
                      procurement_end: e.target.value,
                    })
                  }
                  required
                />
              </div>
            </div>

            <div className="fe05-modal-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setShowDemandModal(false)}
              >
                {t('cancel')}
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={submittingDemand}
              >
                {submittingDemand ? t('publishing') : t('publish')}
              </button>
            </div>
          </form>
        </DialogFrame>
      )}
    </div>
  );
}
