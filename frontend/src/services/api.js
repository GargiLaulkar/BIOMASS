const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

async function publicAuthRequest(endpoint, body) {
  let response;

  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(body)
    });
  } catch {
    const error = new Error('Network request failed');
    error.status = 0;
    error.detail = 'Network request failed';
    error.fieldErrors = null;
    error.retryAfter = null;
    throw error;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    let detail = 'API request failed';
    let fieldErrors = null;

    if (typeof data.detail === 'string') {
      detail = data.detail;
    } else if (Array.isArray(data.detail)) {
      const messages = data.detail
        .map((item) => typeof item?.msg === 'string' ? item.msg : null)
        .filter(Boolean);
      detail = messages.length > 0 ? messages.join(', ') : detail;

      fieldErrors = {};
      for (const item of data.detail) {
        if (!Array.isArray(item?.loc) || typeof item?.msg !== 'string') continue;
        const field = item.loc[item.loc.length - 1];
        if (typeof field === 'string' || typeof field === 'number') {
          fieldErrors[String(field)] = item.msg;
        }
      }
      if (Object.keys(fieldErrors).length === 0) {
        fieldErrors = null;
      }
    } else if (typeof data === 'string') {
      detail = data;
    } else if (typeof data.message === 'string') {
      detail = data.message;
    }

    const retryHeader = response.headers.get('Retry-After');
    const retryAfter = retryHeader !== null && Number.isFinite(Number(retryHeader))
      ? Number(retryHeader)
      : null;

    const error = new Error(detail);
    error.status = response.status;
    error.detail = detail;
    error.fieldErrors = fieldErrors;
    error.retryAfter = retryAfter;
    throw error;
  }

  return data;
}

class ApiService {
  constructor() {
    this.token = localStorage.getItem('bioplan_token') || null;
  }

  setToken(token) {
    this.token = token;
    if (token) {
      localStorage.setItem('bioplan_token', token);
    } else {
      localStorage.removeItem('bioplan_token');
    }
  }

  getToken() {
    return this.token || localStorage.getItem('bioplan_token');
  }

  async request(endpoint, options = {}) {
    const headers = {
      'Content-Type': 'application/json',
      ...(options.headers || {})
    };

    const token = this.getToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const config = {
      ...options,
      headers
    };

    try {
      const response = await fetch(`${API_BASE_URL}${endpoint}`, config);
      
      // If unauthorized, could clear token if needed
      if (response.status === 401 && !endpoint.includes('/auth/login')) {
        this.setToken(null);
      }

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        let errorMsg = 'API request failed';
        if (Array.isArray(data.detail)) {
          errorMsg = data.detail.map(d => {
            const field = d.loc && d.loc.length > 1 ? `${d.loc[d.loc.length - 1]}: ` : '';
            return `${field}${d.msg}`;
          }).join(', ');
        } else if (typeof data.detail === 'string') {
          errorMsg = data.detail;
        } else if (typeof data === 'string') {
          errorMsg = data;
        } else if (data.message) {
          errorMsg = data.message;
        }
        throw new Error(errorMsg);
      }
      return data;
    } catch (err) {
      console.error(`API Error on ${endpoint}:`, err);
      throw err;
    }
  }

  // --- Auth Endpoints ---
  async getMe() {
    return this.request('/api/auth/me');
  }

  async register(name, email, password, role) {
    return this.request('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password, role })
    });
  }

  async login(email, password) {
    const data = await this.request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password })
    });
    if (data.access_token) {
      this.setToken(data.access_token);
    }
    return data;
  }

  async forgotPassword(email) {
    return this.request('/api/auth/forgot-password', {
      method: 'POST',
      body: JSON.stringify({ email })
    });
  }

  async resetPassword(email, token, new_password) {
    return this.request('/api/auth/reset-password', {
      method: 'POST',
      body: JSON.stringify({ email, token, new_password })
    });
  }

  logout() {
    this.setToken(null);
    localStorage.removeItem('bioplan_user');
  }

  // --- Crops Endpoints ---
  async getCrops() {
    return this.request('/api/crops');
  }

  // --- Farms Endpoints ---
  async getFarms() {
    return this.request('/api/farms');
  }

  async getFarmById(id) {
    return this.request(`/api/farms/${id}`);
  }

  async createFarm(farmData) {
    return this.request('/api/farms', {
      method: 'POST',
      body: JSON.stringify(farmData)
    });
  }

  async updateFarmLocation(id, locationData) {
    return this.request(`/api/farms/${id}/location`, {
      method: 'PATCH',
      body: JSON.stringify(locationData)
    });
  }

  async deleteFarm(id) {
    // DELETE returns 204 No Content — fetch still resolves, no JSON body expected.
    const token = this.getToken();
    const response = await fetch(`${API_BASE_URL}/api/farms/${id}`, {
      method: 'DELETE',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      }
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      const msg = typeof data.detail === 'string' ? data.detail : 'Failed to delete farm';
      throw new Error(msg);
    }
  }

  // --- Predictions Endpoints ---
  async predictBiomass(predictionData) {
    return this.request('/api/predictions/biomass', {
      method: 'POST',
      body: JSON.stringify(predictionData)
    });
  }

  async getFarmPrediction(farmId) {
    return this.request(`/api/predictions/${farmId}`);
  }

  // --- Matching Engine Endpoints ---
  async getFarmMatches(farmId) {
    return this.request(`/api/matching/${farmId}`);
  }

  // --- Buyers & Demands Endpoints ---
  async getMyBuyerProfile() {
    return this.request('/api/buyers/me?allow_empty=true');
  }

  async createBuyerProfile(profileData) {
    return this.request('/api/buyers', {
      method: 'POST',
      body: JSON.stringify(profileData)
    });
  }

  async updateBuyerProfile(id, profileData) {
    return this.request(`/api/buyers/${id}`, {
      method: 'PUT',
      body: JSON.stringify(profileData)
    });
  }

  async getAllBuyers() {
    return this.request('/api/buyers');
  }

  async getBuyerById(id) {
    return this.request(`/api/buyers/${id}`);
  }

  async createDemand(demandData) {
    return this.request('/api/demand', {
      method: 'POST',
      body: JSON.stringify(demandData)
    });
  }

  async getMyDemands() {
    return this.request('/api/demand/me');
  }

  async getAllDemands(filters = {}) {
    const params = new URLSearchParams();
    if (filters.biomass_type) params.append('biomass_type', filters.biomass_type);
    if (filters.min_qty) params.append('min_qty', filters.min_qty);
    const queryString = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/api/demand${queryString}`);
  }

  // --- GIS Endpoints ---
  async getNearbyBuyers(farmId, radiusKm = 50.0) {
    return this.request(`/api/gis/nearby-buyers?farm_id=${farmId}&radius_km=${radiusKm}`);
  }

  async getNearbyFarms(buyerId, radiusKm = 50.0) {
    return this.request(`/api/gis/nearby-farms?buyer_id=${buyerId}&radius_km=${radiusKm}`);
  }

  // --- Procurement Applications & Slots ---
  async applyForRequest(payload) {
    return this.request('/api/procurement/apply', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  }

  async getMyApplications() {
    return this.request('/api/procurement/applications/me');
  }

  async getIncomingRequests() {
    return this.request('/api/procurement/requests/incoming');
  }

  async acceptApplication(appId) {
    return this.request(`/api/procurement/applications/${appId}/accept`, {
      method: 'POST'
    });
  }

  async rejectApplication(appId) {
    return this.request(`/api/procurement/applications/${appId}/reject`, {
      method: 'POST'
    });
  }

  async getProcurementSlots() {
    return this.request('/api/procurement/slots');
  }

  async createProcurementSlot(payload) {
    return this.request('/api/procurement/slots', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  }

  async bookProcurementSlot(slotId, farmId) {
    return this.request(`/api/procurement/slots/${slotId}/book`, {
      method: 'POST',
      body: JSON.stringify({ farm_id: farmId })
    });
  }

  async confirmProcurementSlot(slotId) {
    return this.request(`/api/procurement/slots/${slotId}/confirm`, {
      method: 'POST'
    });
  }

  // --- BioPlan AI Assistant ---
  async sendChatMessage(message, history = []) {
    return this.request('/api/chat', {
      method: 'POST',
      body: JSON.stringify({ message, history })
    });
  }
}

export const api = new ApiService();

export function registerFarmer(name, email, password, phone) {
  const body = { name, email, password };
  if (typeof phone === 'string' && phone.trim()) {
    body.phone = phone.trim();
  }
  return publicAuthRequest('/api/auth/farmer/register', body);
}

export function loginFarmer(email, password) {
  return publicAuthRequest('/api/auth/farmer/login', { email, password });
}

export function registerBuyer(name, email, password, phone) {
  const body = { name, email, password };
  if (typeof phone === 'string' && phone.trim()) {
    body.phone = phone.trim();
  }
  return publicAuthRequest('/api/auth/buyer/register', body);
}

export function loginBuyer(email, password) {
  return publicAuthRequest('/api/auth/buyer/login', { email, password });
}

export function requestPasswordReset(email) {
  return publicAuthRequest('/api/auth/forgot-password', { email });
}

export function confirmPasswordReset(token, newPassword) {
  return publicAuthRequest('/api/auth/reset-password', {
    token,
    new_password: newPassword
  });
}
