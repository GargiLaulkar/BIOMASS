import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import PublicLayout from './layouts/PublicLayout';
import AuthLayout from './layouts/AuthLayout';
import LandingPage from './pages/LandingPage';
import FarmerLogin from './pages/FarmerLogin';
import FarmerRegister from './pages/FarmerRegister';
import BuyerLogin from './pages/BuyerLogin';
import BuyerRegister from './pages/BuyerRegister';
import ForgotPassword from './pages/ForgotPassword';
import ResetPassword from './pages/ResetPassword';
import FarmerDashboard from './components/FarmerDashboard';
import BuyerDashboard from './components/BuyerDashboard';

function DashboardRedirect() {
  const { role } = useAuth();
  if (role === 'farmer') return <Navigate to="/farmer/overview" replace />;
  if (role === 'buyer') return <Navigate to="/buyer/overview" replace />;
  return <Navigate to="/" replace />;
}

function RoleGuard({ allowedRole, children }) {
  const { role } = useAuth();
  if (role !== allowedRole) {
    return <Navigate to={role === 'buyer' ? '/buyer/overview' : '/farmer/overview'} replace />;
  }
  return children;
}

function PublicOnlyRoute({ children }) {
  const { user, role, loading } = useAuth();
  if (loading) return null;
  if (user) {
    return <Navigate to={role === 'buyer' ? '/buyer/overview' : '/farmer/overview'} replace />;
  }
  return children;
}

function AuthPageRoute({ children }) {
  const { user, role, loading } = useAuth();
  if (loading) return null;
  if (user) {
    return <Navigate to={role === 'buyer' ? '/buyer/overview' : '/farmer/overview'} replace />;
  }
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<PublicLayout />}>
            <Route path="/" element={<PublicOnlyRoute><LandingPage /></PublicOnlyRoute>} />
            <Route path="/farmer/login" element={<AuthPageRoute><FarmerLogin /></AuthPageRoute>} />
            <Route path="/farmer/register" element={<AuthPageRoute><FarmerRegister /></AuthPageRoute>} />
            <Route path="/buyer/login" element={<AuthPageRoute><BuyerLogin /></AuthPageRoute>} />
            <Route path="/buyer/register" element={<AuthPageRoute><BuyerRegister /></AuthPageRoute>} />
            <Route path="/forgot-password" element={<AuthPageRoute><ForgotPassword /></AuthPageRoute>} />
            <Route path="/reset-password" element={<AuthPageRoute><ResetPassword /></AuthPageRoute>} />
            <Route path="/login" element={<Navigate to="/" replace />} />
            <Route path="/register" element={<Navigate to="/" replace />} />
          </Route>

          <Route element={<AuthLayout />}>
            <Route path="/dashboard" element={<DashboardRedirect />} />
            <Route
              path="/farmer"
              element={
                <RoleGuard allowedRole="farmer">
                  <FarmerDashboard />
                </RoleGuard>
              }
            >
              <Route index element={<Navigate to="/farmer/overview" replace />} />
              <Route path="overview" element={<React.Fragment />} />
              <Route path="portfolio" element={<React.Fragment />} />
              <Route path="estimate" element={<React.Fragment />} />
              <Route path="requests" element={<React.Fragment />} />
              <Route path="gis" element={<React.Fragment />} />
              <Route path="analytics" element={<React.Fragment />} />
              <Route path="matches" element={<React.Fragment />} />
            </Route>
            <Route
              path="/buyer"
              element={
                <RoleGuard allowedRole="buyer">
                  <BuyerDashboard />
                </RoleGuard>
              }
            >
              <Route index element={<Navigate to="/buyer/overview" replace />} />
              <Route path="overview" element={<React.Fragment />} />
              <Route path="demands" element={<React.Fragment />} />
              <Route path="slots" element={<React.Fragment />} />
              <Route path="farms" element={<React.Fragment />} />
              <Route path="gis" element={<React.Fragment />} />
              <Route path="analytics" element={<React.Fragment />} />
            </Route>
            <Route path="*" element={<DashboardRedirect />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
