export const general = () => ({
    url: '/settings',
    method: 'GET'
});

export const update = {
    form: () => ({
        action: '/api/settings',
        method: 'POST'
    })
};

export const testEmail = {
    url: () => '/api/settings/test-email',
    method: 'POST'
};
