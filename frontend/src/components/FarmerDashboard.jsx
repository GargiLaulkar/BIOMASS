import React, { useState, useEffect, useCallback } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { api } from '../services/api';
import BiomassMap from './BiomassMap';
import NearbyBuyersTable from './NearbyBuyersTable';
import MapLegend from './MapLegend';
import PredictionSummary from './PredictionSummary';
import Notice from './Notice';
import DialogFrame from './DialogFrame';
import {
  Plus,
  RefreshCw,
  Trash2,
  Loader2,
  MapPin,
  Building,
  Leaf,
  TrendingUp,
  DollarSign,
  Navigation,
  ClipboardList,
  CalendarClock,
} from 'lucide-react';
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend } from 'chart.js';
import { Bar } from 'react-chartjs-2';
import { useTranslation } from 'react-i18next';

ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend);

function defaultHarvestDate() {
  return new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString().split('T')[0];
}

function createInitialFarm() {
  return {
    farm_name: '',
    latitude: null,
    longitude: null,
    area: 5.0,
    district: '',
    state: '',
    crop_id: 1,
    season: 'Kharif',
    cultivated_area: 5.0,
    expected_harvest_date: defaultHarvestDate(),
  };
}

function getLatestFarmBiomass(farm) {
  const preds = Array.isArray(farm?.biomass_predictions) ? farm.biomass_predictions : [];
  if (preds.length === 0) return 0;
  const latest = preds.reduce((best, cur) => {
    if (!best) return cur;
    return (cur.id ?? 0) > (best.id ?? 0) ? cur : best;
  }, null);
  return Number(latest?.biomass_quantity) || 0;
}

function getFarmerView(pathname) {
  if (pathname.includes('/portfolio')) return 'portfolio';
  if (pathname.includes('/estimate')) return 'estimate';
  if (pathname.includes('/requests')) return 'requests';
  if (pathname.includes('/gis')) return 'gis';
  if (pathname.includes('/analytics')) return 'analytics';
  if (pathname.includes('/matches')) return 'matches';
  return 'overview';
}

export default function FarmerDashboard() {
  const { t } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();
  const activeView = getFarmerView(location.pathname);

  const [farms, setFarms] = useState([]);
  const [crops, setCrops] = useState([]);
  const [selectedFarm, setSelectedFarm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [actionNotice, setActionNotice] = useState(null);
  const [predictionData, setPredictionData] = useState(null);
  const [matchesData, setMatchesData] = useState(null);
  const [matchesError, setMatchesError] = useState(null);
  const [predicting, setPredicting] = useState(false);
  const [matchingLoading, setMatchingLoading] = useState(false);
  const [nearbyBuyers, setNearbyBuyers] = useState([]);
  const [selectedBuyerId, setSelectedBuyerId] = useState(null);
  const [radiusKm, setRadiusKm] = useState(50);

  // Add farm modal state
  const [showAddFarmModal, setShowAddFarmModal] = useState(false);
  const [submittingFarm, setSubmittingFarm] = useState(false);
  const [modalError, setModalError] = useState('');
  const [newFarm, setNewFarm] = useState(createInitialFarm);
  const [locationQuery, setLocationQuery] = useState('');
  const [geocoding, setGeocoding] = useState(false);
  const [geocodeResult, setGeocodeResult] = useState(null);
  const [geocodeError, setGeocodeError] = useState('');
  const [editingFarmLocation, setEditingFarmLocation] = useState(null);
  const [locationEdit, setLocationEdit] = useState({ latitude: '', longitude: '' });
  const [updatingLocation, setUpdatingLocation] = useState(false);
  const [locationEditError, setLocationEditError] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);

  // Live browser geolocation state
  const [liveLocation, setLiveLocation] = useState({
    status: 'idle', // idle | loading | ready | denied | unavailable | timeout | error
    lat: null,
    lon: null,
    place: '',
    message: '',
  });

  // Procurement requests, applications & slots state
  const [openDemands, setOpenDemands] = useState([]);
  const [myApplications, setMyApplications] = useState([]);
  const [slots, setSlots] = useState([]);
  const [procurementLoading, setProcurementLoading] = useState(false);
  const [procurementError, setProcurementError] = useState(null);
  const [applyModalDemand, setApplyModalDemand] = useState(null);
  const [applyForm, setApplyForm] = useState({
    farm_id: '',
    offered_quantity: 5,
    farmer_contact: '',
    notes: '',
  });
  const [applying, setApplying] = useState(false);
  const [applyError, setApplyError] = useState('');

  const [slotForm, setSlotForm] = useState(() => ({
    farm_id: '',
    demand_id: '',
    slot_date: defaultHarvestDate(),
    time_window: '09:00 AM - 12:00 PM',
    quantity_tonnes: 5,
    location_note: '',
  }));
  const [bookingSlot, setBookingSlot] = useState(false);
  const [slotError, setSlotError] = useState('');

  const detectLiveLocation = useCallback((fillAddFarm = false) => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setLiveLocation({
        status: 'unavailable',
        lat: null,
        lon: null,
        place: '',
        message: t('farmer.location.unavailable'),
      });
      return;
    }

    setLiveLocation((prev) => ({
      ...prev,
      status: 'loading',
      message: t('farmer.location.detecting'),
    }));

    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(4));
        const lon = Number(pos.coords.longitude.toFixed(4));

        // Update UI and Add Farm coordinates immediately without waiting on reverse geocoding.
        setLiveLocation({
          status: 'ready',
          lat,
          lon,
          place: '',
          message: '',
        });

        if (fillAddFarm) {
          setGeocodeResult({
            display_name: `${lat}, ${lon}`,
            lat,
            lon,
          });
          setGeocodeError('');
          setNewFarm((prev) => ({
            ...prev,
            latitude: lat,
            longitude: lon,
          }));
        }

        let place = '';
        let district = '';
        let state = '';
        try {
          const controller = new AbortController();
          const timer = setTimeout(() => controller.abort(), 3000);
          const res = await fetch(
            `https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lon}&format=json`,
            { signal: controller.signal }
          );
          clearTimeout(timer);
          if (res.ok) {
            const data = await res.json();
            const addr = data?.address || {};
            district = addr.county || addr.district || addr.city || addr.town || '';
            state = addr.state || '';
            place = data?.display_name
              ? data.display_name.split(',').slice(0, 3).join(',').trim()
              : '';
          }
        } catch {
          // Network or Nominatim may be unreachable; coordinates still work cleanly.
        }

        if (place) {
          setLiveLocation({
            status: 'ready',
            lat,
            lon,
            place,
            message: '',
          });
        }

        if (fillAddFarm && (place || district || state)) {
          if (place) {
            setGeocodeResult({
              display_name: place,
              lat,
              lon,
            });
          }
          setNewFarm((prev) => ({
            ...prev,
            latitude: lat,
            longitude: lon,
            district: district || prev.district,
            state: state || prev.state,
          }));
        }
      },
      (geoErr) => {
        const denied = geoErr?.code === 1;
        const timedOut = geoErr?.code === 3;
        setLiveLocation({
          status: denied ? 'denied' : timedOut ? 'timeout' : 'error',
          lat: null,
          lon: null,
          place: '',
          message: denied
            ? t('farmer.location.permissionDenied')
            : t('farmer.location.failed'),
        });
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 60000 }
    );
  }, [t]);

  const loadFarmDetails = useCallback(
    async (farmId, currentRadius = radiusKm) => {
      try {
        setMatchingLoading(true);
        setMatchesError(null);
        const predRes = await api.getFarmPrediction(farmId).catch(() => null);
        setPredictionData(predRes && predRes.biomass_prediction ? predRes : null);

        let matchRes = null;
        try {
          matchRes = await api.getFarmMatches(farmId);
        } catch {
          setMatchesError(t('farmer.matches.error'));
        }
        setMatchesData(matchRes);

        const gisRes = await api.getNearbyBuyers(farmId, currentRadius).catch(() => []);
        setNearbyBuyers(
          gisRes.map((item) => ({ ...item.buyer, distance_km: item.distance_km }))
        );
        setSelectedBuyerId(null);
      } finally {
        setMatchingLoading(false);
      }
    },
    [radiusKm, t]
  );

  const loadProcurementData = useCallback(async () => {
    setProcurementLoading(true);
    setProcurementError(null);
    try {
      const [demandsRes, appsRes, slotsRes] = await Promise.all([
        api.getAllDemands(),
        api.getMyApplications().catch(() => []),
        api.getProcurementSlots().catch(() => []),
      ]);
      setOpenDemands(Array.isArray(demandsRes) ? demandsRes : []);
      setMyApplications(Array.isArray(appsRes) ? appsRes : []);
      setSlots(Array.isArray(slotsRes) ? slotsRes : []);
    } catch (err) {
      setProcurementError(err.message || t('farmer.loadFailed'));
      setOpenDemands([]);
    } finally {
      setProcurementLoading(false);
    }
  }, [t]);

  const refreshDashboard = useCallback(
    async (preferredFarmId = null) => {
      setLoading(true);
      setError(null);
      try {
        const [farmsRes, cropsRes] = await Promise.all([
          api.getFarms(),
          api.getCrops(),
        ]);
        setFarms(farmsRes);
        setCrops(cropsRes);
        await loadProcurementData();

        if (farmsRes && farmsRes.length > 0) {
          const chosen =
            (preferredFarmId
              ? farmsRes.find((f) => f.id === preferredFarmId)
              : null) || farmsRes[0];
          setSelectedFarm(chosen);
          setSlotForm((prev) => ({
            ...prev,
            farm_id: prev.farm_id || String(chosen.id),
          }));
          await loadFarmDetails(chosen.id);
        } else {
          setSelectedFarm(null);
          setPredictionData(null);
          setMatchesData(null);
          setNearbyBuyers([]);
        }
      } catch (err) {
        setError(err.message || t('farmer.loadFailed'));
      } finally {
        setLoading(false);
      }
    },
    [loadFarmDetails, loadProcurementData, t]
  );

  useEffect(() => {
    let active = true;
    async function init() {
      if (!active) return;
      await refreshDashboard();
      detectLiveLocation(false);
    }
    init();
    return () => {
      active = false;
    };
  }, [refreshDashboard, detectLiveLocation]);

  useEffect(() => {
    let active = true;
    async function syncProcurement() {
      if (!active) return;
      if (activeView === 'matches' || activeView === 'requests') {
        await loadProcurementData();
      }
    }
    syncProcurement();
    return () => {
      active = false;
    };
  }, [activeView, loadProcurementData]);

  const handleSelectFarm = (farm) => {
    setSelectedFarm(farm);
    loadFarmDetails(farm.id);
  };

  const handleRunPrediction = async () => {
    if (!selectedFarm) return;
    setPredicting(true);
    setActionNotice(null);
    try {
      const fCrops = selectedFarm.farm_crops || selectedFarm.crops || [];
      const cropId = fCrops.length > 0 ? fCrops[0].crop_id : 1;
      const cultivatedArea =
        fCrops.length > 0 ? fCrops[0].cultivated_area : selectedFarm.area;
      const harvestDate =
        fCrops.length > 0
          ? fCrops[0].expected_harvest_date
          : new Date().toISOString().split('T')[0];

      await api.predictBiomass({
        farm_id: selectedFarm.id,
        crop_id: cropId,
        cultivated_area: cultivatedArea,
        expected_harvest_date: harvestDate,
      });

      const updatedFarms = await api.getFarms().catch(() => farms);
      setFarms(updatedFarms);
      const updatedChosen =
        updatedFarms.find((f) => f.id === selectedFarm.id) || selectedFarm;
      setSelectedFarm(updatedChosen);
      await loadFarmDetails(selectedFarm.id);
      setActionNotice({ kind: 'success', text: t('farmer.prediction.completed') });
    } catch (err) {
      setActionNotice({
        kind: 'error',
        text: `${t('farmer.prediction.failed')}: ${err.message}`,
      });
    } finally {
      setPredicting(false);
    }
  };

  const handleRadiusChange = async (newRadius) => {
    setRadiusKm(newRadius);
    setSelectedBuyerId(null);
    if (selectedFarm) {
      try {
        const gisRes = await api.getNearbyBuyers(selectedFarm.id, newRadius);
        setNearbyBuyers(
          gisRes.map((item) => ({ ...item.buyer, distance_km: item.distance_km }))
        );
      } catch {
        // Retain previous nearby buyers if radius query fails.
      }
    }
  };

  const geocodeLocation = async (query) => {
    const q = query.trim();
    if (!q) return;
    setGeocoding(true);
    setGeocodeError('');
    setGeocodeResult(null);
    try {
      const url = `https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(
        q
      )}&format=json&limit=1&countrycodes=in&addressdetails=1`;
      const res = await fetch(url, {
        headers: { 'User-Agent': 'BioPlanAI/1.0 (agricultural-biomass-platform)' },
      });
      if (!res.ok) throw new Error(t('farmer.modal.geocodingUnavailable'));
      const results = await res.json();
      if (!results || results.length === 0) {
        setGeocodeError(t('farmer.modal.locationNotFound'));
        return;
      }
      const hit = results[0];
      const lat = parseFloat(hit.lat);
      const lon = parseFloat(hit.lon);
      const addr = hit.address || {};
      const district =
        addr.county || addr.district || addr.city || addr.town || addr.village || '';
      const state = addr.state || '';
      setGeocodeResult({ display_name: hit.display_name, lat, lon });
      setNewFarm((prev) => ({
        ...prev,
        latitude: lat,
        longitude: lon,
        district: district || prev.district,
        state: state || prev.state,
      }));
    } catch (err) {
      setGeocodeError(`${t('farmer.modal.geocodingFailed')}: ${err.message}`);
    } finally {
      setGeocoding(false);
    }
  };

  const resetModal = () => {
    setShowAddFarmModal(false);
    setLocationQuery('');
    setGeocodeResult(null);
    setGeocodeError('');
    setModalError('');
    setNewFarm(createInitialFarm());
  };

  const handleCreateFarm = async (e) => {
    e.preventDefault();
    setModalError('');
    const latitude = Number(newFarm.latitude);
    const longitude = Number(newFarm.longitude);
    if (
      !Number.isFinite(latitude) ||
      !Number.isFinite(longitude) ||
      latitude < -90 || latitude > 90 ||
      longitude < -180 || longitude > 180
    ) {
      setGeocodeError(t('farmer.modal.locationRequired'));
      return;
    }
    setSubmittingFarm(true);
    try {
      const payload = {
        farm_name: newFarm.farm_name,
        latitude,
        longitude,
        area: parseFloat(newFarm.area),
        district: newFarm.district,
        state: newFarm.state,
        crops: [
          {
            crop_id: parseInt(newFarm.crop_id, 10),
            season: newFarm.season,
            cultivated_area: parseFloat(newFarm.cultivated_area),
            expected_harvest_date: newFarm.expected_harvest_date,
          },
        ],
      };
      const created = await api.createFarm(payload);
      resetModal();
      await refreshDashboard(created.id);
      setActionNotice({ kind: 'success', text: t('farmer.modal.createdSuccess') });
    } catch (err) {
      setModalError(`${t('farmer.modal.createFailed')}: ${err.message}`);
    } finally {
      setSubmittingFarm(false);
    }
  };

  const handleDeleteFarm = async (farmId) => {
    setDeletingId(farmId);
    try {
      await api.deleteFarm(farmId);
      const remaining = farms.filter((f) => f.id !== farmId);
      setFarms(remaining);
      if (selectedFarm?.id === farmId) {
        const next = remaining[0] || null;
        setSelectedFarm(next);
        setPredictionData(null);
        setMatchesData(null);
        setMatchesError(null);
        setNearbyBuyers([]);
        setSelectedBuyerId(null);
        if (next) await loadFarmDetails(next.id);
      }
      setActionNotice({ kind: 'success', text: t('farmer.portfolio.deletedSuccess') });
    } catch (err) {
      setActionNotice({
        kind: 'error',
        text: `${t('farmer.portfolio.deleteFailed')}: ${err.message}`,
      });
    } finally {
      setDeletingId(null);
      setConfirmDeleteId(null);
    }
  };

  const openLocationEditor = (farm) => {
    setEditingFarmLocation(farm);
    setLocationEdit({
      latitude: String(farm.latitude ?? ''),
      longitude: String(farm.longitude ?? ''),
    });
    setLocationEditError('');
  };

  const handleUpdateFarmLocation = async (e) => {
    e.preventDefault();
    if (!editingFarmLocation) return;

    const latitude = Number(locationEdit.latitude);
    const longitude = Number(locationEdit.longitude);
    if (
      !Number.isFinite(latitude) ||
      !Number.isFinite(longitude) ||
      latitude < -90 || latitude > 90 ||
      longitude < -180 || longitude > 180
    ) {
      setLocationEditError(t('farmer.modal.locationRequired'));
      return;
    }

    setUpdatingLocation(true);
    setLocationEditError('');
    try {
      const updatedFarm = await api.updateFarmLocation(editingFarmLocation.id, { latitude, longitude });
      setFarms((previous) => previous.map((farm) => (
        farm.id === updatedFarm.id ? { ...farm, ...updatedFarm } : farm
      )));
      if (selectedFarm?.id === updatedFarm.id) {
        setSelectedFarm((farm) => ({ ...farm, ...updatedFarm }));
      }
      setEditingFarmLocation(null);
    } catch (err) {
      setLocationEditError(err.message || t('farmer.modal.locationRequired'));
    } finally {
      setUpdatingLocation(false);
    }
  };

  const openApplyModal = (demand) => {
    const defaultFarm = selectedFarm || farms[0] || null;
    setApplyError('');
    setApplyModalDemand(demand);
    setApplyForm({
      farm_id: defaultFarm ? String(defaultFarm.id) : '',
      offered_quantity:
        predictionData?.biomass_prediction?.biomass_quantity ||
        defaultFarm?.area ||
        10,
      farmer_contact: '',
      notes: '',
    });
  };

  const handleSubmitApplication = async (e) => {
    e.preventDefault();
    if (!applyModalDemand) return;
    setApplyError('');
    setApplying(true);
    try {
      await api.applyForRequest({
        demand_id: applyModalDemand.id,
        farm_id: parseInt(applyForm.farm_id, 10),
        offered_quantity: parseFloat(applyForm.offered_quantity),
        farmer_contact: applyForm.farmer_contact.trim() || null,
        notes: applyForm.notes.trim() || null,
      });
      setApplyModalDemand(null);
      await loadProcurementData();
      setActionNotice({ kind: 'success', text: t('farmer.requests.appliedSuccess') });
    } catch (err) {
      setApplyError(err.message || t('farmer.requests.applyFailed'));
    } finally {
      setApplying(false);
    }
  };

  const handleFarmerBookNewSlot = async (e) => {
    e.preventDefault();
    setSlotError('');
    if (!slotForm.farm_id || !slotForm.demand_id) {
      setSlotError(t('farmer.slots.selectFarmAndRequest'));
      return;
    }
    setBookingSlot(true);
    try {
      await api.createProcurementSlot({
        farm_id: parseInt(slotForm.farm_id, 10),
        demand_id: parseInt(slotForm.demand_id, 10),
        slot_date: slotForm.slot_date,
        time_window: slotForm.time_window,
        quantity_tonnes: parseFloat(slotForm.quantity_tonnes),
        location_note: slotForm.location_note.trim() || null,
      });
      await loadProcurementData();
      setActionNotice({ kind: 'success', text: t('farmer.slots.bookedSuccess') });
    } catch (err) {
      setSlotError(err.message || t('farmer.slots.bookFailed'));
    } finally {
      setBookingSlot(false);
    }
  };

  const handleClaimAvailableSlot = async (slotId) => {
    const farm = selectedFarm || farms[0];
    if (!farm) {
      setActionNotice({ kind: 'error', text: t('farmer.slots.needFarmFirst') });
      return;
    }
    try {
      await api.bookProcurementSlot(slotId, farm.id);
      await loadProcurementData();
      setActionNotice({ kind: 'success', text: t('farmer.slots.bookedSuccess') });
    } catch (err) {
      setActionNotice({
        kind: 'error',
        text: err.message || t('farmer.slots.bookFailed'),
      });
    }
  };

  const fixed2 = (value) =>
    value == null || !Number.isFinite(Number(value))
      ? t('farmer.prediction.notAvailable')
      : Number(value).toFixed(2);

  const totalFarms = farms.length;
  const totalBiomass = farms.reduce(
    (acc, f) => acc + getLatestFarmBiomass(f),
    0
  );
  const bestMatch = matchesData?.matches?.[0] || null;
  const chartData = {
    labels: farms.map((f) => f.farm_name),
    datasets: [
      {
        label: t('area'),
        data: farms.map((f) => f.area),
        backgroundColor: '#0F3B6C',
        borderColor: '#0A2A4E',
        borderWidth: 1,
      },
      {
        label: t('farmer.analytics.biomassSeries'),
        data: farms.map((f) => getLatestFarmBiomass(f)),
        backgroundColor: '#1E7B34',
        borderColor: '#1E7B34',
        borderWidth: 1,
      },
    ],
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        labels: {
          color: '#1B2430',
          font: { family: 'Noto Sans', size: 12 },
        },
      },
    },
    scales: {
      x: {
        ticks: { color: '#4A5568' },
        grid: { color: '#C9D1DC' },
        title: {
          display: true,
          text: t('farmer.analytics.xAxis'),
          color: '#1B2430',
          font: { family: 'Noto Sans', size: 12, weight: '600' },
        },
      },
      y: {
        beginAtZero: true,
        ticks: { color: '#4A5568' },
        grid: { color: '#C9D1DC' },
        title: {
          display: true,
          text: t('farmer.analytics.yAxis'),
          color: '#1B2430',
          font: { family: 'Noto Sans', size: 12, weight: '600' },
        },
      },
    },
  };

  const statusLabel = (st) => {
    if (st === 'accepted') return t('common.status.accepted');
    if (st === 'rejected') return t('common.status.rejected');
    if (st === 'confirmed') return t('common.status.confirmed');
    if (st === 'booked') return t('common.status.booked');
    if (st === 'available') return t('common.status.available');
    return t('common.status.pending');
  };

  const availableBuyerSlots = slots.filter((s) => s.status === 'available');
  const myBookedSlots = slots.filter((s) => s.status !== 'available');

  return (
    <div className="fe05-dashboard">
      {loading && <Notice kind="info">{t('farmer.loading')}</Notice>}
      {error && <Notice kind="error">{error}</Notice>}
      {actionNotice && <Notice kind={actionNotice.kind}>{actionNotice.text}</Notice>}

      <section className="fe05-dashboard-header" aria-labelledby="fe05-dashboard-heading">
        <div>
          <h1 id="fe05-dashboard-heading">{t('farmerDashboard')}</h1>
          <p>{t('farmerManageDesc')}</p>
        </div>
        <div className="fe06-header-actions">
          <button
            type="button"
            className="btn btn-green"
            onClick={() => setShowAddFarmModal(true)}
          >
            <Plus size={18} aria-hidden="true" />
            <span>{t('addFarm')}</span>
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => refreshDashboard(selectedFarm?.id)}
          >
            <RefreshCw size={16} aria-hidden="true" />
            <span>{t('refresh')}</span>
          </button>
        </div>
      </section>

      {activeView === 'overview' && (
        <>
          <section className="fe05-summary-grid" aria-label={t('farmer.summaryHeading')}>
            <div className="fe05-summary-card">
              <Leaf size={20} aria-hidden="true" />
              <div>
                <strong>{totalFarms}</strong>
                <span>{t('registeredFarms')}</span>
              </div>
            </div>
            <div className="fe05-summary-card">
              <TrendingUp size={20} aria-hidden="true" />
              <div>
                <strong>
                  {totalBiomass > 0
                    ? `${fixed2(totalBiomass)} t`
                    : predictionData?.biomass_prediction?.biomass_quantity != null
                      ? `${fixed2(predictionData.biomass_prediction.biomass_quantity)} t`
                      : t('farmer.prediction.notAvailable')}
                </strong>
                <span>{t('totalBiomass')}</span>
              </div>
            </div>
            <div className="fe05-summary-card">
              <Building size={20} aria-hidden="true" />
              <div>
                <strong>{nearbyBuyers.length}</strong>
                <span>{t('nearbyBuyers')}</span>
              </div>
            </div>
            <div className="fe05-summary-card">
              <DollarSign size={20} aria-hidden="true" />
              <div>
                <strong>
                  {bestMatch?.estimated_profit != null
                    ? `₹${fixed2(bestMatch.estimated_profit)}`
                    : t('farmer.prediction.notAvailable')}
                </strong>
                <span>{t('farmer.summary.maxEstimatedProfit')}</span>
              </div>
            </div>
          </section>

          <section className="fe05-section" aria-labelledby="fe05-live-loc-heading">
            <div className="fe05-section-header">
              <h2 id="fe05-live-loc-heading">{t('farmer.location.heading')}</h2>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => detectLiveLocation(false)}
              >
                <Navigation size={16} aria-hidden="true" />
                <span>{t('farmer.location.detectButton')}</span>
              </button>
            </div>
            {liveLocation.status === 'loading' && (
              <Notice kind="info">{t('farmer.location.detecting')}</Notice>
            )}
            {liveLocation.status === 'ready' && (
              <div className="live-location-box" role="status" aria-live="polite">
                <p>
                  <strong>{t('farmer.location.detectedLabel')}:</strong>{' '}
                  {liveLocation.lat}, {liveLocation.lon}
                  {liveLocation.place ? ` (${liveLocation.place})` : ''}
                </p>
              </div>
            )}
            {(liveLocation.status === 'denied' ||
              liveLocation.status === 'unavailable' ||
              liveLocation.status === 'error') && (
              <Notice kind="error">{liveLocation.message}</Notice>
            )}
          </section>

          <section className="fe05-section" aria-labelledby="fe05-quick-actions-heading">
            <h2 id="fe05-quick-actions-heading">{t('farmer.overview.quickLinks')}</h2>
            <div className="fe06-header-actions">
              <button
                type="button"
                className="btn btn-green"
                onClick={() => navigate('/farmer/portfolio')}
              >
                <Leaf size={16} aria-hidden="true" />
                <span>{t('portfolio')}</span>
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => navigate('/farmer/estimate')}
              >
                <TrendingUp size={16} aria-hidden="true" />
                <span>{t('prediction')}</span>
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => navigate('/farmer/requests')}
              >
                <ClipboardList size={16} aria-hidden="true" />
                <span>{t('farmer.nav.requests')}</span>
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => navigate('/farmer/matches')}
              >
                <Building size={16} aria-hidden="true" />
                <span>{t('matches')}</span>
              </button>
            </div>
          </section>
        </>
      )}

      {activeView === 'portfolio' && (
        <section id="section-portfolio" className="fe05-section" aria-labelledby="fe05-portfolio-heading">
          <div className="fe05-section-header">
            <h2 id="fe05-portfolio-heading">{t('farmPortfolio')}</h2>
            <button
              type="button"
              className="btn btn-green"
              onClick={() => setShowAddFarmModal(true)}
            >
              <Plus size={16} aria-hidden="true" />
              <span>{t('addFarm')}</span>
            </button>
          </div>
          {farms.length === 0 ? (
            <div className="fe05-empty">
              <p>{t('noFarms')}</p>
              <p>{t('farmerRegisterDesc')}</p>
              <button
                type="button"
                className="btn btn-green"
                onClick={() => setShowAddFarmModal(true)}
              >
                <Plus size={16} aria-hidden="true" />
                <span>{t('createFarm')}</span>
              </button>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="fe05-table">
                <caption>{t('farmer.portfolio.caption')}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('farmer.portfolio.name')}</th>
                    <th scope="col">{t('farmer.portfolio.crop')}</th>
                    <th scope="col">{t('farmer.portfolio.area')}</th>
                    <th scope="col">{t('farmer.portfolio.state')}</th>
                    <th scope="col">{t('farmer.portfolio.district')}</th>
                    <th scope="col">{t('farmer.portfolio.status')}</th>
                    <th scope="col">{t('farmer.portfolio.actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {farms.map((farm) => {
                    const isSelected = selectedFarm?.id === farm.id;
                    const farmCrops = farm.farm_crops || farm.crops || [];
                    const cropNames = farmCrops
                      .map((entry) => entry.crop?.crop_name || `${t('farmer.portfolio.crop')} #${entry.crop_id}`)
                      .join(', ');
                    const isPendingDelete = confirmDeleteId === farm.id;
                    const isDeleting = deletingId === farm.id;
                    return (
                      <tr key={farm.id} className={isSelected ? 'fe05-row-selected' : undefined}>
                        <th scope="row">
                          <button
                            type="button"
                            className="fe05-table-link"
                            onClick={() => handleSelectFarm(farm)}
                          >
                            {farm.farm_name}
                          </button>
                        </th>
                        <td>{cropNames || t('farmer.prediction.notAvailable')}</td>
                        <td>{fixed2(farm.area)} ha</td>
                        <td>{farm.state}</td>
                        <td>{farm.district}</td>
                        <td>
                          {isSelected
                            ? t('farmer.portfolio.selected')
                            : t('farmer.portfolio.registered')}
                        </td>
                        <td>
                          {!isPendingDelete ? (
                            <div className="fe05-confirm-actions">
                              <button
                                type="button"
                                className="btn btn-primary btn-sm"
                                onClick={() => {
                                  handleSelectFarm(farm);
                                  navigate('/farmer/estimate');
                                }}
                              >
                                <span>{t('farmer.prediction.run')}</span>
                              </button>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={() => openLocationEditor(farm)}
                              >
                                <MapPin size={14} aria-hidden="true" />
                                <span>{t('farmer.modal.location')}</span>
                              </button>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={() => setConfirmDeleteId(farm.id)}
                                disabled={isDeleting}
                              >
                                <Trash2 size={14} aria-hidden="true" />
                                <span>{t('farmer.portfolio.delete')}</span>
                              </button>
                            </div>
                          ) : (
                            <div className="fe05-confirm-actions">
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={() => setConfirmDeleteId(null)}
                              >
                                {t('cancel')}
                              </button>
                              <button
                                type="button"
                                className="btn btn-warning btn-sm"
                                onClick={() => handleDeleteFarm(farm.id)}
                                disabled={isDeleting}
                              >
                                {isDeleting
                                  ? t('farmer.portfolio.deleting')
                                  : t('farmer.portfolio.confirmDelete')}
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {activeView === 'estimate' && (
        <section id="section-prediction" className="fe05-section" aria-labelledby="fe05-prediction-heading">
          <div className="fe05-section-header">
            <h2 id="fe05-prediction-heading">{t('farmer.prediction.heading')}</h2>
            <div className="fe06-header-actions">
              {farms.length > 0 && (
                <div className="fe05-field-inline">
                  <label htmlFor="estimate-farm-select">{t('farmer.portfolio.name')}</label>
                  <select
                    id="estimate-farm-select"
                    value={selectedFarm?.id || ''}
                    onChange={(e) => {
                      const f = farms.find((x) => x.id === parseInt(e.target.value, 10));
                      if (f) handleSelectFarm(f);
                    }}
                  >
                    {farms.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.farm_name} ({f.district})
                      </option>
                    ))}
                  </select>
                </div>
              )}
              {selectedFarm && (
                <button
                  type="button"
                  className="btn btn-green"
                  onClick={handleRunPrediction}
                  disabled={predicting}
                >
                  {predicting ? (
                    <>
                      <Loader2 size={16} aria-hidden="true" />
                      <span>{t('runningMLModel')}</span>
                    </>
                  ) : (
                    <>
                      <RefreshCw size={16} aria-hidden="true" />
                      <span>{t('farmer.prediction.run')}</span>
                    </>
                  )}
                </button>
              )}
            </div>
          </div>

          {!selectedFarm ? (
            <div className="fe05-empty">
              <p>{t('noFarms')}</p>
              <button
                type="button"
                className="btn btn-green"
                onClick={() => setShowAddFarmModal(true)}
              >
                <Plus size={16} aria-hidden="true" />
                <span>{t('createFarm')}</span>
              </button>
            </div>
          ) : predictionData?.biomass_prediction ? (
            <PredictionSummary prediction={predictionData} farm={selectedFarm} />
          ) : (
            <div className="fe05-empty">
              <p>{t('noPredictionText')}</p>
              <button
                type="button"
                className="btn btn-green"
                onClick={handleRunPrediction}
                disabled={predicting}
              >
                {t('farmer.prediction.runNow')}
              </button>
            </div>
          )}
        </section>
      )}

      {activeView === 'requests' && (
        <>
          <section className="fe05-section" aria-labelledby="fe05-open-requests-heading">
            <div className="fe05-section-header">
              <h2 id="fe05-open-requests-heading">{t('farmer.requests.openHeading')}</h2>
              <button type="button" className="btn btn-secondary" onClick={loadProcurementData}>
                <RefreshCw size={16} aria-hidden="true" />
                <span>{t('refresh')}</span>
              </button>
            </div>
            {openDemands.length === 0 ? (
              <Notice kind="info">{t('farmer.requests.noneOpen')}</Notice>
            ) : (
              <div className="table-wrap">
                <table className="fe05-table">
                  <caption>{t('farmer.requests.openCaption')}</caption>
                  <thead>
                    <tr>
                      <th scope="col">{t('companyName')}</th>
                      <th scope="col">{t('biomass')}</th>
                      <th scope="col">{t('quantity')}</th>
                      <th scope="col">{t('price')}</th>
                      <th scope="col">{t('timeline')}</th>
                      <th scope="col">{t('farmer.portfolio.actions')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {openDemands.map((d) => (
                      <tr key={d.id}>
                        <th scope="row">{d.buyer?.company_name || t('map.unknownFacility')}</th>
                        <td>{d.biomass_type}</td>
                        <td>{Number(d.required_quantity).toFixed(2)} t</td>
                        <td>₹{Number(d.offered_price).toFixed(2)} /t</td>
                        <td>
                          {d.procurement_start} – {d.procurement_end}
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-green btn-sm"
                            onClick={() => openApplyModal(d)}
                            disabled={farms.length === 0}
                          >
                            {t('farmer.requests.applyButton')}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="fe05-section" aria-labelledby="fe05-my-apps-heading">
            <h2 id="fe05-my-apps-heading">{t('farmer.requests.myAppsHeading')}</h2>
            {myApplications.length === 0 ? (
              <Notice kind="info">{t('farmer.requests.noApps')}</Notice>
            ) : (
              <div className="table-wrap">
                <table className="fe05-table">
                  <thead>
                    <tr>
                      <th scope="col">{t('companyName')}</th>
                      <th scope="col">{t('farmName')}</th>
                      <th scope="col">{t('biomass')}</th>
                      <th scope="col">{t('farmer.requests.offeredQty')}</th>
                      <th scope="col">{t('farmer.portfolio.status')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {myApplications.map((app) => (
                      <tr key={app.id}>
                        <th scope="row">{app.company_name || t('map.unknownFacility')}</th>
                        <td>{app.farm_name || '-'}</td>
                        <td>{app.biomass_type || '-'}</td>
                        <td>{Number(app.offered_quantity).toFixed(2)} t</td>
                        <td>
                          <span className={`status-badge status-badge--${app.status}`}>
                            {statusLabel(app.status)}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="fe05-section" aria-labelledby="fe05-slots-heading">
            <h2 id="fe05-slots-heading">{t('farmer.slots.heading')}</h2>
            {slotError && <Notice kind="error">{slotError}</Notice>}
            <form onSubmit={handleFarmerBookNewSlot} className="fe05-panel">
              <h3>{t('farmer.slots.bookFormHeading')}</h3>
              <div className="fe05-form-grid">
                <div className="form-group">
                  <label className="form-label" htmlFor="farmer-slot-farm">
                    {t('farmName')}
                  </label>
                  <select
                    id="farmer-slot-farm"
                    className="form-control"
                    value={slotForm.farm_id}
                    onChange={(e) => setSlotForm({ ...slotForm, farm_id: e.target.value })}
                    required
                  >
                    <option value="">{t('farmer.slots.chooseFarm')}</option>
                    {farms.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.farm_name} ({f.district})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="farmer-slot-demand">
                    {t('farmer.slots.selectRequest')}
                  </label>
                  <select
                    id="farmer-slot-demand"
                    className="form-control"
                    value={slotForm.demand_id}
                    onChange={(e) => setSlotForm({ ...slotForm, demand_id: e.target.value })}
                    required
                  >
                    <option value="">{t('farmer.slots.chooseRequest')}</option>
                    {openDemands.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.buyer?.company_name || t('map.unknownFacility')} — {d.biomass_type}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="farmer-slot-date">
                    {t('farmer.slots.date')}
                  </label>
                  <input
                    id="farmer-slot-date"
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
                  <label className="form-label" htmlFor="farmer-slot-window">
                    {t('farmer.slots.timeWindow')}
                  </label>
                  <select
                    id="farmer-slot-window"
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
                  <label className="form-label" htmlFor="farmer-slot-qty">
                    {t('farmer.slots.quantity')}
                  </label>
                  <input
                    id="farmer-slot-qty"
                    type="number"
                    step="0.5"
                    min="0.5"
                    className="form-control"
                    value={slotForm.quantity_tonnes}
                    onChange={(e) => setSlotForm({ ...slotForm, quantity_tonnes: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="farmer-slot-note">
                    {t('farmer.slots.pickupNote')}
                  </label>
                  <input
                    id="farmer-slot-note"
                    type="text"
                    className="form-control"
                    value={slotForm.location_note}
                    onChange={(e) => setSlotForm({ ...slotForm, location_note: e.target.value })}
                  />
                </div>
              </div>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={bookingSlot || farms.length === 0 || openDemands.length === 0}
              >
                <CalendarClock size={16} aria-hidden="true" />
                <span>{t('farmer.slots.bookButton')}</span>
              </button>
            </form>

            {availableBuyerSlots.length > 0 && (
              <div className="fe05-panel">
                <h3>{t('farmer.slots.availableFromBuyers')}</h3>
                <div className="table-wrap">
                  <table className="fe05-table">
                    <thead>
                      <tr>
                        <th scope="col">{t('companyName')}</th>
                        <th scope="col">{t('farmer.slots.date')}</th>
                        <th scope="col">{t('farmer.slots.timeWindow')}</th>
                        <th scope="col">{t('farmer.slots.quantity')}</th>
                        <th scope="col">{t('farmer.portfolio.actions')}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {availableBuyerSlots.map((s) => (
                        <tr key={s.id}>
                          <th scope="row">{s.company_name || '-'}</th>
                          <td>{s.slot_date}</td>
                          <td>{s.time_window}</td>
                          <td>{Number(s.quantity_tonnes).toFixed(2)} t</td>
                          <td>
                            <button
                              type="button"
                              className="btn btn-green btn-sm"
                              onClick={() => handleClaimAvailableSlot(s.id)}
                              disabled={farms.length === 0}
                            >
                              {t('farmer.slots.claimButton')}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {myBookedSlots.length > 0 && (
              <div className="fe05-panel">
                <h3>{t('farmer.slots.mySlotsHeading')}</h3>
                <div className="table-wrap">
                  <table className="fe05-table">
                    <thead>
                      <tr>
                        <th scope="col">{t('companyName')}</th>
                        <th scope="col">{t('farmName')}</th>
                        <th scope="col">{t('farmer.slots.date')}</th>
                        <th scope="col">{t('farmer.slots.timeWindow')}</th>
                        <th scope="col">{t('farmer.slots.quantity')}</th>
                        <th scope="col">{t('farmer.portfolio.status')}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {myBookedSlots.map((s) => (
                        <tr key={s.id}>
                          <th scope="row">{s.company_name || '-'}</th>
                          <td>{s.farm_name || '-'}</td>
                          <td>{s.slot_date}</td>
                          <td>{s.time_window}</td>
                          <td>{Number(s.quantity_tonnes).toFixed(2)} t</td>
                          <td>
                            <span className={`status-badge status-badge--${s.status}`}>
                              {statusLabel(s.status)}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </section>
        </>
      )}

      {activeView === 'gis' && (
        <section id="section-gis" className="fe05-section" aria-labelledby="fe05-gis-heading">
          <div className="fe05-section-header">
            <h2 id="fe05-gis-heading">{t('farmer.gis.heading')}</h2>
            <div className="fe05-field-inline">
              <label htmlFor="farmer-gis-radius">{t('farmer.gis.radius')}</label>
              <select
                id="farmer-gis-radius"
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
            farms={selectedFarm ? [selectedFarm] : farms}
            buyers={nearbyBuyers}
            selectedFarm={selectedFarm}
            radiusKm={radiusKm}
            height="500px"
            selectedId={selectedBuyerId}
            onSelect={setSelectedBuyerId}
          />
          <MapLegend primaryRole="farm" radiusKm={radiusKm} />
          <NearbyBuyersTable
            buyers={nearbyBuyers}
            selectedId={selectedBuyerId}
            onSelect={setSelectedBuyerId}
          />
          <p className="fe05-small-note">
            {t('farmer.gis.nearbyCount', { count: nearbyBuyers.length, radius: radiusKm })}
          </p>
        </section>
      )}

      {activeView === 'analytics' && (
        <section id="section-analytics" className="fe05-section" aria-labelledby="fe05-analytics-heading">
          <h2 id="fe05-analytics-heading">{t('farmer.analytics.heading')}</h2>
          {farms.length === 0 ? (
            <Notice kind="info">{t('farmer.analytics.empty')}</Notice>
          ) : (
            <div
              className="fe05-chart"
              role="img"
              aria-label={t('farmer.analytics.chartLabel')}
            >
              <Bar data={chartData} options={chartOptions} />
            </div>
          )}
        </section>
      )}

      {activeView === 'matches' && (
        <>
          <section id="section-matches" className="fe05-section" aria-labelledby="fe05-matches-heading">
            <div className="fe05-section-header">
              <h2 id="fe05-matches-heading">{t('farmer.matches.heading')}</h2>
              <div className="fe06-header-actions">
                {matchingLoading && (
                  <span role="status" aria-live="polite">
                    {t('computingMatches')}
                  </span>
                )}
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => {
                    if (selectedFarm) loadFarmDetails(selectedFarm.id);
                    loadProcurementData();
                  }}
                >
                  <RefreshCw size={16} aria-hidden="true" />
                  <span>{t('refresh')}</span>
                </button>
              </div>
            </div>
            <p className="fe05-table-caption">{t('farmer.matches.caption')}</p>
            {matchesError ? (
              <Notice kind="error">{matchesError}</Notice>
            ) : matchesData?.matches && matchesData.matches.length > 0 ? (
              <div className="table-wrap">
                <table className="fe05-table">
                  <caption>{t('farmer.matches.tableCaption')}</caption>
                  <thead>
                    <tr>
                      <th scope="col">{t('farmer.matches.facility')}</th>
                      <th scope="col">{t('farmer.matches.distance')}</th>
                      <th scope="col">{t('farmer.matches.transportCost')}</th>
                      <th scope="col">{t('farmer.matches.indicativePrice')}</th>
                      <th scope="col">{t('farmer.matches.expectedProfit')}</th>
                      <th scope="col">{t('farmer.matches.score')}</th>
                      {matchesData.matches.some((m) => m.reason_text != null) && (
                        <th scope="col">{t('farmer.matches.reason')}</th>
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {matchesData.matches.map((match, index) => (
                      <tr key={match.id ?? index}>
                        <th scope="row">
                          {match.buyer?.company_name || t('farmer.prediction.notAvailable')}
                          {match.buyer?.contact_information
                            ? ` — ${match.buyer.contact_information}`
                            : ''}
                        </th>
                        <td>
                          {match.distance_km != null
                            ? `${fixed2(match.distance_km)} km`
                            : t('farmer.prediction.notAvailable')}
                        </td>
                        <td>
                          {match.estimated_transport_cost != null
                            ? `₹${fixed2(match.estimated_transport_cost)}`
                            : t('farmer.prediction.notAvailable')}
                        </td>
                        <td>
                          {match.estimated_price != null
                            ? `₹${fixed2(match.estimated_price)}/t`
                            : t('farmer.prediction.notAvailable')}
                        </td>
                        <td>
                          {match.estimated_profit != null
                            ? `₹${fixed2(match.estimated_profit)}`
                            : t('farmer.prediction.notAvailable')}
                        </td>
                        <td>
                          {match.match_score != null
                            ? fixed2(match.match_score)
                            : t('farmer.prediction.notAvailable')}
                        </td>
                        {matchesData.matches.some((m) => m.reason_text != null) && (
                          <td>{match.reason_text || t('farmer.prediction.notAvailable')}</td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : !matchingLoading ? (
              <Notice kind="info">{t('farmer.matches.empty')}</Notice>
            ) : null}
          </section>

          <section className="fe05-section" aria-labelledby="fe05-matches-open-requests-heading">
            <div className="fe05-section-header">
              <h2 id="fe05-matches-open-requests-heading">{t('farmer.requests.openHeading')}</h2>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => navigate('/farmer/requests')}
              >
                <ClipboardList size={16} aria-hidden="true" />
                <span>{t('farmer.nav.requests')}</span>
              </button>
            </div>
            {procurementError ? (
              <Notice kind="error">{procurementError}</Notice>
            ) : procurementLoading ? (
              <p role="status" aria-live="polite">{t('loading')}</p>
            ) : openDemands.length === 0 ? (
              <Notice kind="info">{t('farmer.requests.noneOpen')}</Notice>
            ) : (
              <div className="table-wrap">
                <table className="fe05-table">
                  <caption>{t('farmer.requests.openCaption')}</caption>
                  <thead>
                    <tr>
                      <th scope="col">{t('companyName')}</th>
                      <th scope="col">{t('biomass')}</th>
                      <th scope="col">{t('quantity')}</th>
                      <th scope="col">{t('price')}</th>
                      <th scope="col">{t('timeline')}</th>
                      <th scope="col">{t('farmer.portfolio.actions')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {openDemands.map((d) => (
                      <tr key={d.id}>
                        <th scope="row">{d.buyer?.company_name || t('map.unknownFacility')}</th>
                        <td>{d.biomass_type}</td>
                        <td>{Number(d.required_quantity).toFixed(2)} t</td>
                        <td>₹{Number(d.offered_price).toFixed(2)} /t</td>
                        <td>{d.procurement_start} – {d.procurement_end}</td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-green btn-sm"
                            onClick={() => openApplyModal(d)}
                            disabled={farms.length === 0}
                          >
                            {t('farmer.requests.applyButton')}
                          </button>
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

      {showAddFarmModal && (
        <DialogFrame labelledBy="fe05-register-heading" onClose={resetModal} className="fe05-modal">
          <h2 id="fe05-register-heading">{t('farmer.modal.heading')}</h2>
          <p>{t('farmer.modal.description')}</p>
          {modalError && <Notice kind="error">{modalError}</Notice>}
          <form onSubmit={handleCreateFarm}>
            <div className="form-group">
              <label className="form-label" htmlFor="farmer-name">
                {t('farmer.modal.name')}
              </label>
              <input
                id="farmer-name"
                type="text"
                className="form-control"
                value={newFarm.farm_name}
                onChange={(e) => setNewFarm({ ...newFarm, farm_name: e.target.value })}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="farmer-location">
                {t('farmer.modal.location')}
              </label>
              <div className="fe05-location-row">
                <input
                  id="farmer-location"
                  type="text"
                  className="form-control"
                  value={locationQuery}
                  onChange={(e) => {
                    setLocationQuery(e.target.value);
                    setGeocodeResult(null);
                    setGeocodeError('');
                    setNewFarm((prev) => ({ ...prev, latitude: null, longitude: null }));
                  }}
                  onBlur={() => geocodeLocation(locationQuery)}
                />
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => geocodeLocation(locationQuery)}
                  disabled={geocoding || !locationQuery.trim()}
                >
                  {geocoding ? (
                    <>
                      <Loader2 size={15} aria-hidden="true" />
                      <span>{t('farmer.modal.locating')}</span>
                    </>
                  ) : (
                    <>
                      <MapPin size={15} aria-hidden="true" />
                      <span>{t('farmer.modal.locate')}</span>
                    </>
                  )}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => detectLiveLocation(true)}
                >
                  <Navigation size={15} aria-hidden="true" />
                  <span>{t('farmer.location.useLive')}</span>
                </button>
              </div>
              {geocoding && (
                <p role="status" aria-live="polite">
                  {t('farmer.modal.locating')}
                </p>
              )}
              {geocodeResult && !geocoding && (
                <p role="status" aria-live="polite">
                  {t('farmer.modal.locatedNear')}:{' '}
                  {geocodeResult.display_name.split(',').slice(0, 3).join(',')} (
                  {geocodeResult.lat.toFixed(4)}, {geocodeResult.lon.toFixed(4)})
                </p>
              )}
              {geocodeError && !geocoding && <Notice kind="error">{geocodeError}</Notice>}
              {liveLocation.message && !geocoding && <Notice kind="error">{liveLocation.message}</Notice>}
            </div>

            <div className="fe05-form-grid">
              <div className="form-group">
                <label className="form-label" htmlFor="farmer-latitude">{t('latitude')}</label>
                <input
                  id="farmer-latitude"
                  type="number"
                  step="0.0001"
                  min="-90"
                  max="90"
                  className="form-control"
                  value={newFarm.latitude ?? ''}
                  onChange={(e) => setNewFarm((prev) => ({ ...prev, latitude: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="farmer-longitude">{t('longitude')}</label>
                <input
                  id="farmer-longitude"
                  type="number"
                  step="0.0001"
                  min="-180"
                  max="180"
                  className="form-control"
                  value={newFarm.longitude ?? ''}
                  onChange={(e) => setNewFarm((prev) => ({ ...prev, longitude: e.target.value }))}
                  required
                />
              </div>
            </div>

            <div className="fe05-form-grid">
              <div className="form-group">
                <label className="form-label" htmlFor="farmer-area">
                  {t('farmer.modal.area')}
                </label>
                <input
                  id="farmer-area"
                  type="number"
                  step="0.1"
                  className="form-control"
                  value={newFarm.area}
                  onChange={(e) =>
                    setNewFarm({
                      ...newFarm,
                      area: e.target.value,
                      cultivated_area: e.target.value,
                    })
                  }
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="farmer-district">
                  {t('farmer.modal.district')}
                </label>
                <input
                  id="farmer-district"
                  type="text"
                  className="form-control"
                  value={newFarm.district}
                  onChange={(e) => setNewFarm({ ...newFarm, district: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="farmer-state">
                  {t('farmer.modal.state')}
                </label>
                <input
                  id="farmer-state"
                  type="text"
                  className="form-control"
                  value={newFarm.state}
                  onChange={(e) => setNewFarm({ ...newFarm, state: e.target.value })}
                  required
                />
              </div>
            </div>

            <fieldset className="fe05-crop-fieldset">
              <legend>{t('farmer.modal.cropSection')}</legend>
              <div className="fe05-form-grid-two">
                <div className="form-group">
                  <label className="form-label" htmlFor="farmer-crop">
                    {t('farmer.modal.crop')}
                  </label>
                  <select
                    id="farmer-crop"
                    className="form-control"
                    value={newFarm.crop_id}
                    onChange={(e) => setNewFarm({ ...newFarm, crop_id: e.target.value })}
                  >
                    {crops.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.crop_name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="farmer-season">
                    {t('farmer.modal.season')}
                  </label>
                  <select
                    id="farmer-season"
                    className="form-control"
                    value={newFarm.season}
                    onChange={(e) => setNewFarm({ ...newFarm, season: e.target.value })}
                  >
                    <option value="Kharif">{t('farmer.modal.kharif')}</option>
                    <option value="Rabi">{t('farmer.modal.rabi')}</option>
                  </select>
                </div>
              </div>
              <div className="fe05-form-grid-two">
                <div className="form-group">
                  <label className="form-label" htmlFor="farmer-cultivated-area">
                    {t('farmer.modal.cultivatedArea')}
                  </label>
                  <input
                    id="farmer-cultivated-area"
                    type="number"
                    step="0.1"
                    className="form-control"
                    value={newFarm.cultivated_area}
                    onChange={(e) =>
                      setNewFarm({ ...newFarm, cultivated_area: e.target.value })
                    }
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="farmer-harvest">
                    {t('farmer.modal.harvestDate')}
                  </label>
                  <input
                    id="farmer-harvest"
                    type="date"
                    className="form-control"
                    value={newFarm.expected_harvest_date}
                    onChange={(e) =>
                      setNewFarm({ ...newFarm, expected_harvest_date: e.target.value })
                    }
                    required
                  />
                </div>
              </div>
            </fieldset>

            <div className="fe05-modal-actions">
              <button type="button" className="btn btn-secondary" onClick={resetModal}>
                {t('cancel')}
              </button>
              <button
                type="submit"
                className="btn btn-green"
                disabled={submittingFarm}
              >
                {submittingFarm
                  ? t('farmer.modal.registering')
                  : t('farmer.modal.register')}
              </button>
            </div>
          </form>
        </DialogFrame>
      )}

      {editingFarmLocation && (
        <DialogFrame
          labelledBy="fe05-edit-location-heading"
          onClose={() => setEditingFarmLocation(null)}
          className="fe05-modal"
        >
          <h2 id="fe05-edit-location-heading">{t('farmer.modal.location')}</h2>
          <p>{editingFarmLocation.farm_name}</p>
          {locationEditError && <Notice kind="error">{locationEditError}</Notice>}
          <form onSubmit={handleUpdateFarmLocation}>
            <div className="fe05-form-grid">
              <div className="form-group">
                <label className="form-label" htmlFor="edit-farmer-latitude">{t('latitude')}</label>
                <input
                  id="edit-farmer-latitude"
                  type="number"
                  step="0.0001"
                  min="-90"
                  max="90"
                  className="form-control"
                  value={locationEdit.latitude}
                  onChange={(e) => setLocationEdit((previous) => ({ ...previous, latitude: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="edit-farmer-longitude">{t('longitude')}</label>
                <input
                  id="edit-farmer-longitude"
                  type="number"
                  step="0.0001"
                  min="-180"
                  max="180"
                  className="form-control"
                  value={locationEdit.longitude}
                  onChange={(e) => setLocationEdit((previous) => ({ ...previous, longitude: e.target.value }))}
                  required
                />
              </div>
            </div>
            <div className="fe05-modal-actions">
              <button type="button" className="btn btn-secondary" onClick={() => setEditingFarmLocation(null)}>
                {t('cancel')}
              </button>
              <button type="submit" className="btn btn-green" disabled={updatingLocation}>
                {updatingLocation ? t('loading') : t('save')}
              </button>
            </div>
          </form>
        </DialogFrame>
      )}

      {applyModalDemand && (
        <DialogFrame
          labelledBy="fe05-apply-heading"
          onClose={() => setApplyModalDemand(null)}
          className="fe05-modal"
        >
          <h2 id="fe05-apply-heading">{t('farmer.requests.applyTitle')}</h2>
          <p>
            {applyModalDemand.buyer?.company_name || t('map.unknownFacility')} —{' '}
            {applyModalDemand.biomass_type} ({applyModalDemand.required_quantity} t)
          </p>
          {applyError && <Notice kind="error">{applyError}</Notice>}
          <form onSubmit={handleSubmitApplication}>
            <div className="form-group">
              <label className="form-label" htmlFor="apply-farm-select">
                {t('farmName')}
              </label>
              <select
                id="apply-farm-select"
                className="form-control"
                value={applyForm.farm_id}
                onChange={(e) => setApplyForm({ ...applyForm, farm_id: e.target.value })}
                required
              >
                {farms.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.farm_name} ({f.district}, {f.state})
                  </option>
                ))}
              </select>
            </div>
            <div className="fe05-form-grid-two">
              <div className="form-group">
                <label className="form-label" htmlFor="apply-qty">
                  {t('farmer.requests.offeredQty')}
                </label>
                <input
                  id="apply-qty"
                  type="number"
                  step="0.5"
                  min="0.5"
                  className="form-control"
                  value={applyForm.offered_quantity}
                  onChange={(e) =>
                    setApplyForm({ ...applyForm, offered_quantity: e.target.value })
                  }
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="apply-contact">
                  {t('farmer.requests.contactInput')}
                </label>
                <input
                  id="apply-contact"
                  type="text"
                  className="form-control"
                  value={applyForm.farmer_contact}
                  onChange={(e) =>
                    setApplyForm({ ...applyForm, farmer_contact: e.target.value })
                  }
                  placeholder="+91 98XXXXXXXX"
                />
              </div>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="apply-notes">
                {t('farmer.requests.notesLabel')}
              </label>
              <input
                id="apply-notes"
                type="text"
                className="form-control"
                value={applyForm.notes}
                onChange={(e) => setApplyForm({ ...applyForm, notes: e.target.value })}
              />
            </div>
            <div className="fe05-modal-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setApplyModalDemand(null)}
              >
                {t('cancel')}
              </button>
              <button type="submit" className="btn btn-green" disabled={applying}>
                {applying ? t('farmer.requests.submitting') : t('farmer.requests.submitApply')}
              </button>
            </div>
          </form>
        </DialogFrame>
      )}
    </div>
  );
}
