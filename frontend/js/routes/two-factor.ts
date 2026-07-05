export const disable = {
  form: () => ({
    action: '/api/settings/two-factor/disable',
    method: 'POST'
  })
};

export const enable = {
  form: () => ({
    action: '/api/settings/two-factor/enable',
    method: 'POST'
  })
};

export const confirm = {
  form: () => ({
    action: '/api/settings/two-factor/confirm',
    method: 'POST'
  })
};

export const regenerateRecoveryCodes = {
  form: () => ({
    action: '/api/settings/two-factor/regenerate-recovery-codes',
    method: 'POST'
  })
};

export const qrCode = () => ({
  url: '/api/settings/two-factor/qr-code',
  method: 'GET'
});

export const secretKey = () => ({
  url: '/api/settings/two-factor/secret-key',
  method: 'GET'
});

export const recoveryCodes = () => ({
  url: '/api/settings/two-factor/recovery-codes',
  method: 'GET'
});
