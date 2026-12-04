import React, { createContext, useContext, useState, useEffect } from 'react';
import {
  api,
  loginFarmer,
  loginBuyer,
  registerFarmer,
  registerBuyer
} from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const savedUser = localStorage.getItem('bioplan_user');
    if (!savedUser) return null;
    try {
      const parsed = JSON.parse(savedUser);
      if (parsed && parsed.email) {
        const sanitized = { name: parsed.name || null, role: parsed.role, token: parsed.token };
        localStorage.setItem('bioplan_user', JSON.stringify(sanitized));
        return sanitized;
      }
      return parsed;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(false);
  const [authError, setAuthError] = useState(null);

  useEffect(() => {
    // Keep token in api sync and hydrate user name without storing email
    const token = localStorage.getItem('bioplan_token');
    if (token) {
      api.setToken(token);
      if (!user?.name) {
        api.getMe().then((me) => {
          if (me?.name) {
            const hydrated = { name: me.name, role: me.role, token };
            setUser(hydrated);
            localStorage.setItem('bioplan_user', JSON.stringify(hydrated));
          }
        }).catch(() => {});
      }
    }
  }, [user?.name]);

  const login = async (email, password) => {
    setLoading(true);
    setAuthError(null);
    try {
      const data = await api.login(email, password);
      let displayName = data.name || null;
      if (!displayName) {
        try {
          const me = await api.getMe();
          displayName = me?.name || null;
        } catch {
          displayName = null;
        }
      }
      const userData = {
        name: displayName,
        role: data.role,
        token: data.access_token
      };
      setUser(userData);
      localStorage.setItem('bioplan_user', JSON.stringify(userData));
      return userData;
    } catch (err) {
      setAuthError(err.message || 'Login failed');
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const register = async (name, email, password, role) => {
    setLoading(true);
    setAuthError(null);
    try {
      await api.register(name, email, password, role);
      // Automatically login after successful registration
      return await login(email, password);
    } catch (err) {
      setAuthError(err.message || 'Registration failed');
      throw err;
    } finally {
      setLoading(false);
    }
  };

  // --- FE-03a role-aware auth foundations ---
  const loginWithRole = async (role, email, password) => {
    if (role !== 'farmer' && role !== 'buyer') {
      throw new Error('Role must be exactly "farmer" or "buyer"');
    }

    setLoading(true);
    setAuthError(null);
    try {
      const data = role === 'farmer'
        ? await loginFarmer(email, password)
        : await loginBuyer(email, password);

      if (data.role !== role) {
        throw new Error('Account role mismatch');
      }

      api.setToken(data.access_token);
      let displayName = data.name || null;
      if (!displayName) {
        try {
          const me = await api.getMe();
          displayName = me?.name || null;
        } catch {
          displayName = null;
        }
      }
      const userData = {
        name: displayName,
        role: data.role,
        token: data.access_token
      };
      setUser(userData);
      localStorage.setItem('bioplan_user', JSON.stringify(userData));
      return userData;
    } catch (err) {
      setAuthError(err.message || 'Login failed');
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const registerWithRole = async (role, { name, email, password }) => {
    if (role !== 'farmer' && role !== 'buyer') {
      throw new Error('Role must be exactly "farmer" or "buyer"');
    }

    setLoading(true);
    setAuthError(null);
    try {
      if (role === 'farmer') {
        await registerFarmer(name, email, password);
      } else {
        await registerBuyer(name, email, password);
      }
      return await loginWithRole(role, email, password);
    } catch (err) {
      setAuthError(err.message || 'Registration failed');
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    api.logout();
    setUser(null);
    localStorage.removeItem('bioplan_user');
    localStorage.removeItem('bioplan_token');
    window.location.href = '/';
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        role: user?.role || null,
        loading,
        authError,
        login,
        register,
        logout,
        setAuthError,
        loginWithRole,
        registerWithRole
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
