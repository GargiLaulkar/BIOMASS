import React, { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { validateRegistration } from '../services/validation';
import Notice from './Notice';
import BioPlanLogo from './BioPlanLogo';
import PasswordInput from './PasswordInput';

function registerError(error, t) {
  if (error?.message === 'Account role mismatch') return t('auth.error.credentials');
  if (error?.status === 400 && error.detail === 'Email is already registered') return t('auth.error.duplicateEmail');
  if (error?.status === 429) return t('auth.error.rateLimit', { seconds: error.retryAfter ?? 60 });
  if (error?.status === 0) return t('auth.error.network');
  return t('auth.error.generic');
}

export default function RegisterForm({ role }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { registerWithRole } = useAuth();
  const otherRole = role === 'farmer' ? 'buyer' : 'farmer';
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errors, setErrors] = useState({});
  const [fieldErrors, setFieldErrors] = useState({});
  const [notice, setNotice] = useState(null);
  const [sending, setSending] = useState(false);
  const refs = { name: useRef(null), email: useRef(null), password: useRef(null), confirmPassword: useRef(null) };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setNotice(null);
    setFieldErrors({});
    const validation = validateRegistration({ name, email, password, confirmPassword });
    setErrors(validation);
    const firstError = ['name', 'email', 'password', 'confirmPassword'].find((field) => validation[field]);
    if (firstError) {
      refs[firstError].current?.focus();
      return;
    }

    setSending(true);
    try {
      await registerWithRole(role, { name: name.trim(), email: email.trim(), password });
      navigate('/dashboard', { replace: true });
    } catch (error) {
      if (error.status === 422 && error.fieldErrors) {
        setFieldErrors(error.fieldErrors);
      }
      setNotice(registerError(error, t));
    } finally {
      setSending(false);
    }
  };

  const fieldMessage = (field) => {
    if (fieldErrors[field]) {
      if (field === 'name') return t('auth.error.fieldName');
      if (field === 'email') return t('auth.error.fieldEmail');
      if (field === 'password') return t('auth.error.fieldPassword');
    }
    return null;
  };

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="auth-card-logo">
        <BioPlanLogo size={36} showText />
      </div>
      {notice && <Notice kind="error">{notice}</Notice>}
      {['name', 'email', 'password', 'confirmPassword'].map((field) => {
        const values = { name, email, password, confirmPassword };
        const setters = { name: setName, email: setEmail, password: setPassword, confirmPassword: setConfirmPassword };
        const isPasswordField = field === 'password' || field === 'confirmPassword';
        const inputType = field === 'email' ? 'email' : 'text';
        const autoComplete = field === 'name' ? 'name' : field === 'email' ? 'email' : 'new-password';
        const labelKey = field === 'confirmPassword' ? 'auth.confirmPassword' : `auth.${field}`;
        const validationError = errors[field];
        const serverField = fieldMessage(field);
        const describedBy = validationError || serverField ? `${role}-register-${field}-error` : field === 'password' ? `${role}-register-password-help` : undefined;
        return (
          <div className="form-group" key={field}>
            <label className="form-label" htmlFor={`${role}-register-${field}`}>{t(labelKey)}</label>
            {isPasswordField ? (
              <PasswordInput
                id={`${role}-register-${field}`}
                inputRef={refs[field]}
                autoComplete={autoComplete}
                value={values[field]}
                onChange={(event) => setters[field](event.target.value)}
                ariaInvalid={Boolean(validationError || serverField)}
                ariaDescribedBy={describedBy}
              />
            ) : (
              <input
                id={`${role}-register-${field}`}
                ref={refs[field]}
                type={inputType}
                className="form-control"
                autoComplete={autoComplete}
                value={values[field]}
                onChange={(event) => setters[field](event.target.value)}
                aria-invalid={Boolean(validationError || serverField)}
                aria-describedby={describedBy}
              />
            )}
            {field === 'password' && (
              <div id={`${role}-register-password-help`} className="fe03b-field-help">
                {t('auth.passwordRule')}
              </div>
            )}
            {(validationError || serverField) && (
              <div id={`${role}-register-${field}-error`} className="fe03b-field-error">
                {validationError
                  ? t(`auth.validation.${validationError.code.replaceAll('.', '-')}`, validationError.params)
                  : serverField}
              </div>
            )}
          </div>
        );
      })}

      <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={sending}>
        {sending ? t('auth.creatingAccount') : t('auth.createAccount')}
      </button>
      <div className="fe03b-auth-links">
        <Link to={`/${role}/login`}>{t('auth.alreadyHaveAccount')}</Link>
        <Link to={`/${otherRole}/login`}>
          {t(otherRole === 'buyer' ? 'auth.otherLoginBuyer' : 'auth.otherLoginFarmer')}
        </Link>
      </div>
    </form>
  );
}
