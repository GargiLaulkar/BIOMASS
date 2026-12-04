import React, { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { useTranslation } from 'react-i18next';

export default function PasswordInput({
  id,
  inputRef,
  value,
  onChange,
  autoComplete,
  ariaInvalid,
  ariaDescribedBy,
  required = false,
}) {
  const { t } = useTranslation();
  const [visible, setVisible] = useState(false);

  return (
    <div className="password-input-wrap">
      <input
        id={id}
        ref={inputRef}
        type={visible ? 'text' : 'password'}
        className="form-control password-input-wrap__field"
        autoComplete={autoComplete}
        value={value}
        onChange={onChange}
        aria-invalid={ariaInvalid}
        aria-describedby={ariaDescribedBy}
        required={required}
      />
      <button
        type="button"
        className="password-toggle-btn"
        aria-label={visible ? t('auth.hidePassword') : t('auth.showPassword')}
        aria-pressed={visible}
        onClick={() => setVisible((prev) => !prev)}
      >
        {visible ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
        <span className="password-toggle-btn__text">
          {visible ? t('auth.hidePasswordShort') : t('auth.showPasswordShort')}
        </span>
      </button>
    </div>
  );
}
