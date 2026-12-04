import React, { useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { validateResetPassword } from '../services/validation';
import { confirmPasswordReset } from '../services/api';
import Notice from '../components/Notice';
import BioPlanLogo from '../components/BioPlanLogo';
import PasswordInput from '../components/PasswordInput';

export default function ResetPassword() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const urlToken = searchParams.get('token');
  const [token, setToken] = useState(urlToken || '');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errors, setErrors] = useState({});
  const [tokenError, setTokenError] = useState(false);
  const [notice, setNotice] = useState(null);
  const [sending, setSending] = useState(false);
  const tokenRef = useRef(null);
  const passwordRef = useRef(null);
  const confirmRef = useRef(null);

  React.useEffect(() => {
    if (urlToken) {
      navigate('/reset-password', { replace: true });
    }
  }, [urlToken, navigate]);

  const submitReset = async (event) => {
    event.preventDefault();
    setNotice(null);
    setTokenError(false);
    const validation = validateResetPassword({ password, confirmPassword });
    setErrors(validation);
    if (!token.trim()) {
      setTokenError(true);
      tokenRef.current?.focus();
      setNotice(t('auth.error.invalidReset'));
      return;
    }
    const firstError = ['password', 'confirmPassword'].find((field) => validation[field]);
    if (firstError) {
      (firstError === 'password' ? passwordRef : confirmRef).current?.focus();
      return;
    }

    setSending(true);
    try {
      await confirmPasswordReset(token.trim(), password);
      setNotice(t('auth.resetSuccess'));
    } catch (error) {
      if ([400, 401, 422].includes(error.status)) {
        setNotice(t('auth.error.invalidReset'));
      } else if (error.status === 429) {
        setNotice(t('auth.error.rateLimit', { seconds: error.retryAfter ?? 60 }));
      } else if (error.status === 0) {
        setNotice(t('auth.error.network'));
      } else {
        setNotice(t('auth.error.generic'));
      }
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="fe03b-auth-page">
      <div className="glass-panel fe03b-auth-card">
        <div className="auth-card-logo">
          <BioPlanLogo size={36} showText />
        </div>
        <h2>{t('auth.resetPasswordTitle')}</h2>
        {notice && <Notice kind={notice === t('auth.resetSuccess') ? 'success' : 'error'}>{notice}</Notice>}
        <form onSubmit={submitReset} noValidate>
          {!urlToken && (
            <div className="form-group">
              <label className="form-label" htmlFor="reset-token">{t('auth.resetToken')}</label>
              <input
                id="reset-token"
                ref={tokenRef}
                type="text"
                className="form-control"
                value={token}
                onChange={(event) => setToken(event.target.value)}
                autoComplete="off"
                aria-invalid={tokenError}
                aria-describedby={tokenError ? 'reset-token-error' : undefined}
              />
              {tokenError && <div id="reset-token-error" className="fe03b-field-error">{t('auth.validation.field-required')}</div>}
            </div>
          )}
          <div className="form-group">
            <label className="form-label" htmlFor="reset-password">{t('auth.newPassword')}</label>
            <PasswordInput
              id="reset-password"
              inputRef={passwordRef}
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              ariaInvalid={Boolean(errors.password)}
              ariaDescribedBy={errors.password ? 'reset-password-error' : 'reset-password-help'}
            />
            <div id="reset-password-help" className="fe03b-field-help">{t('auth.passwordRule')}</div>
            {errors.password && <div id="reset-password-error" className="fe03b-field-error">{t(`auth.validation.${errors.password.code.replaceAll('.', '-')}`, errors.password.params)}</div>}
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="reset-confirm-password">{t('auth.confirmNewPassword')}</label>
            <PasswordInput
              id="reset-confirm-password"
              inputRef={confirmRef}
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              ariaInvalid={Boolean(errors.confirmPassword)}
              ariaDescribedBy={errors.confirmPassword ? 'reset-confirm-password-error' : undefined}
            />
            {errors.confirmPassword && <div id="reset-confirm-password-error" className="fe03b-field-error">{t(`auth.validation.${errors.confirmPassword.code.replaceAll('.', '-')}`)}</div>}
          </div>
          <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={sending}>
            {sending ? t('auth.savingPassword') : t('auth.savePassword')}
          </button>
        </form>
        <div className="fe03b-auth-links">
          <Link to="/forgot-password">{t('auth.requestReset')}</Link>
          <Link to="/farmer/login">{t('auth.farmerLogin')}</Link>
          <Link to="/buyer/login">{t('auth.buyerLogin')}</Link>
        </div>
      </div>
    </div>
  );
}
