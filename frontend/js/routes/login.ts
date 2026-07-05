export const store = {
  form: () => ({
    action: '/api/auth/login',
    method: 'POST'
  })
};
export const storeFace = {
  form: () => ({
    action: '/api/auth/login/face',
    method: 'POST'
  })
};
