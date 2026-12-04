import React, { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { validateForgotPassword } from '../services/validation';
import { requestPasswordReset } from '../services/api';
import Notice from '../components/Notice';

export default function ForgotPassword() {
  const { t } = useTranslation();
  const [email, setEmail] = useState('');
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [noticeKind, setNoticeKind] = useState('success');
  const [sending, setSending] = useState(false);
  const emailRef = useRef(null);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setNotice(null);
    setNoticeKind('success');
    setError(null);
    const validation = validateForgotPassword({ email });
    if (validation.email) {
      setError(validation.email);
      emailRef.current?.focus();
      return;
    }
    setSending(true);
    try {
      await requestPasswordReset(email.trim());
      setNotice(t('auth.resetInstructions'));
    } catch (requestError) {
      setNoticeKind('error');
      if (requestError.status === 429) {
        setNotice(t('auth.error.rateLimit', { seconds: requestError.retryAfter ?? 60 }));
      } else if (requestError.status === 0) {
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
        <h2>{t('auth.forgotPasswordTitle')}</h2>
        {notice && <Notice kind={noticeKind}>{notice}</Notice>}
        {import.meta.env.DEV && (
          <Notice kind="info">{t('auth.devResetNote')}</Notice>
        )}
        <form onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label className="form-label" htmlFor="forgot-email">{t('auth.email')}</label>
            <input
              id="forgot-email"
              ref={emailRef}
              type="email"
              className="form-control"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              aria-invalid={Boolean(error)}
              aria-describedby={error ? 'forgot-email-error' : undefined}
            />
            {error && <div id="forgot-email-error" className="fe03b-field-error">{t(`auth.validation.${error.code.replaceAll('.', '-')}`)}</div>}
          </div>
          <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={sending}>
            {sending ? t('auth.sendingReset') : t('auth.requestReset')}
          </button>
        </form>
        <div className="fe03b-auth-links">
          <Link to="/farmer/login">{t('auth.farmerLogin')}</Link>
          <Link to="/buyer/login">{t('auth.buyerLogin')}</Link>
        </div>
      </div>
    </div>
  );
}
