import React, { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { validateLogin } from '../services/validation';
import Notice from './Notice';
import BioPlanLogo from './BioPlanLogo';
import PasswordInput from './PasswordInput';

function loginErrorKey(error, t) {
  if (error?.message === 'Account role mismatch' || error?.status === 401) return t('auth.error.credentials');
  if (error?.status === 429) return t('auth.error.rateLimit', { seconds: error.retryAfter ?? 60 });
  if (error?.status === 0) return t('auth.error.network');
  return t('auth.error.generic');
}

export default function LoginForm({ role }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { loginWithRole } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState({});
  const [notice, setNotice] = useState(null);
  const [sending, setSending] = useState(false);
  const emailRef = useRef(null);
  const passwordRef = useRef(null);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setNotice(null);
    const validation = validateLogin({ email, password });
    setErrors(validation);
    if (validation.email || validation.password) {
      (validation.email ? emailRef : passwordRef).current?.focus();
      return;
    }

    setSending(true);
    try {
      await loginWithRole(role, email.trim(), password);
      navigate('/dashboard', { replace: true });
    } catch (error) {
      setNotice(loginErrorKey(error, t));
    } finally {
      setSending(false);
    }
  };

  const otherRole = role === 'farmer' ? 'buyer' : 'farmer';

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="auth-card-logo">
        <BioPlanLogo size={36} showText />
      </div>
      {notice && <Notice kind="error">{notice}</Notice>}
      <div className="form-group">
        <label className="form-label" htmlFor={`${role}-login-email`}>{t('auth.email')}</label>
        <input
          id={`${role}-login-email`}
          ref={emailRef}
          type="email"
          className="form-control"
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          aria-invalid={Boolean(errors.email)}
          aria-describedby={errors.email ? `${role}-login-email-error` : undefined}
        />
        {errors.email && <div id={`${role}-login-email-error`} className="fe03b-field-error">{t(`auth.validation.${errors.email.code.replaceAll('.', '-')}`)}</div>}
      </div>

      <div className="form-group">
        <label className="form-label" htmlFor={`${role}-login-password`}>{t('auth.password')}</label>
        <PasswordInput
          id={`${role}-login-password`}
          inputRef={passwordRef}
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          ariaInvalid={Boolean(errors.password)}
          ariaDescribedBy={errors.password ? `${role}-login-password-error` : undefined}
        />
        {errors.password && <div id={`${role}-login-password-error`} className="fe03b-field-error">{t(`auth.validation.${errors.password.code.replaceAll('.', '-')}`)}</div>}
      </div>

      <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={sending}>
        {sending ? t('auth.signingIn') : t('auth.signIn')}
      </button>

      <div className="fe03b-auth-links">
        <Link to="/forgot-password">{t('auth.forgotPassword')}</Link>
        <Link to={`/${role}/register`}>{t('auth.newHereRegister')}</Link>
        <Link to={`/${otherRole}/login`}>
          {t(otherRole === 'buyer' ? 'auth.otherLoginBuyer' : 'auth.otherLoginFarmer')}
        </Link>
      </div>
    </form>
  );
}
