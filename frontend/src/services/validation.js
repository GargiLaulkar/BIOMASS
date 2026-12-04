export const NAME_MAX_LENGTH = 100;
export const EMAIL_MAX_LENGTH = 254;
export const PASSWORD_MIN_LENGTH = 10;
export const PASSWORD_MAX_BYTES = 72;

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const LETTER_PATTERN = /[A-Za-z]/;
const DIGIT_PATTERN = /\d/;
const PHONE_PATTERN = /^[6-9]\d{9}$/;

export function validateName(value) {
  const trimmed = typeof value === 'string' ? value.trim() : '';

  if (!trimmed) {
    return { code: 'name.required', params: {} };
  }
  const hasControlCharacters = Array.from(trimmed).some((character) => {
    const codePoint = character.codePointAt(0);
    return codePoint <= 0x1F || (codePoint >= 0x7F && codePoint <= 0x9F);
  });
  if (hasControlCharacters) {
    return { code: 'name.controlChars', params: {} };
  }
  if (trimmed.length < 2) {
    return { code: 'name.tooShort', params: { min: 2 } };
  }
  if (trimmed.length > NAME_MAX_LENGTH) {
    return { code: 'name.tooLong', params: { max: NAME_MAX_LENGTH } };
  }
  return null;
}

export function validateEmail(value) {
  const trimmed = typeof value === 'string' ? value.trim() : '';

  if (!trimmed || trimmed.length > EMAIL_MAX_LENGTH || !EMAIL_PATTERN.test(trimmed)) {
    return { code: 'email.invalid', params: {} };
  }
  return null;
}

export function validatePassword(value) {
  if (typeof value !== 'string' || value.length < PASSWORD_MIN_LENGTH) {
    return { code: 'password.tooShort', params: { min: PASSWORD_MIN_LENGTH } };
  }

  const byteLength = new TextEncoder().encode(value).length;
  if (byteLength > PASSWORD_MAX_BYTES) {
    return { code: 'password.tooLongBytes', params: { maxBytes: PASSWORD_MAX_BYTES } };
  }
  if (!LETTER_PATTERN.test(value)) {
    return { code: 'password.needLetter', params: {} };
  }
  if (!DIGIT_PATTERN.test(value)) {
    return { code: 'password.needDigit', params: {} };
  }
  return null;
}

export function validatePhone(value) {
  if (value === undefined || value === null || value === '') {
    return null;
  }

  const trimmed = String(value).trim();
  if (!trimmed) {
    return null;
  }
  if (!PHONE_PATTERN.test(trimmed)) {
    return { code: 'phone.invalid', params: {} };
  }
  return null;
}

export function validateRequired(value) {
  if (typeof value !== 'string' ? value === undefined || value === null : value.trim() === '') {
    return { code: 'field.required', params: {} };
  }
  return null;
}

export function validateLogin({ email, password }) {
  return {
    email: validateEmail(email),
    password: validateRequired(password)
  };
}

export function validateRegistration({ name, email, password, confirmPassword }) {
  const errors = {
    name: validateName(name),
    email: validateEmail(email),
    password: validatePassword(password),
    confirmPassword: null
  };

  if (confirmPassword !== undefined && confirmPassword !== null && password !== confirmPassword) {
    errors.confirmPassword = { code: 'confirm.mismatch', params: {} };
  }
  return errors;
}

export function validateForgotPassword({ email }) {
  return {
    email: validateEmail(email)
  };
}

export function validateResetPassword({ password, confirmPassword }) {
  const errors = {
    password: validatePassword(password),
    confirmPassword: null
  };

  if (password !== confirmPassword) {
    errors.confirmPassword = { code: 'confirm.mismatch', params: {} };
  }
  return errors;
}

export function hasErrors(errorsObject) {
  return Object.values(errorsObject || {}).some((error) => error !== null && error !== undefined);
}
