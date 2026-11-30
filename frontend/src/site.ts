/** True when the app is opened on the administrator host (admin.localhost, admin.example.com, ...). */
export const isAdminSite = (): boolean => window.location.hostname.toLowerCase().startsWith('admin.')
