export const request = () => '/forgot-password';
export const email = {
  form: () => ({
    action: '/api/auth/forgot-password',
    method: 'POST'
  })
};
export const update = {
  form: () => ({
    action: '/api/auth/reset-password',
    method: 'POST'
  })
};
