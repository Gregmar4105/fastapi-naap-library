const SecurityController = {
  update: {
    form: () => ({
      action: '/api/settings/password',
      method: 'POST'
    })
  }
};
export default SecurityController;
