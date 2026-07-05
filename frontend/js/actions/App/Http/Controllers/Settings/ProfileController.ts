const ProfileController = {
  update: {
    form: () => ({
      action: '/api/settings/profile',
      method: 'POST'
    })
  },
  destroy: {
    form: () => ({
      action: '/api/settings/profile',
      method: 'DELETE'
    })
  }
};
export default ProfileController;
