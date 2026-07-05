export const send = Object.assign(
  () => '/api/auth/email/verification-notification',
  {
    form: () => ({
      action: '/api/auth/email/verification-notification',
      method: 'POST'
    })
  }
);

export const verify = () => '/api/auth/email/verify';
