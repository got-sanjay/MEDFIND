import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { api, ApiError } from '../../services/api';
import type { AdminOverview } from '../../types/admin';

export const useAdminOverview = () => {
  const { logout } = useAuth();
  const [data, setData] = useState<AdminOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    api
      .getAdminOverview(controller.signal)
      .then(setData)
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        // An expired or invalid token cannot be recovered; sign out so the user can sign in again.
        if (err instanceof ApiError && err.status === 401) return logout();
        setData(null);
        if (err instanceof ApiError && err.status === 403) {
          setError('The server says this account is not an administrator.');
        } else if (err instanceof ApiError && err.status === 404) {
          setError('The admin API was not found. Restart the backend so it loads the new /admin routes.');
        } else {
          setError(err instanceof Error ? err.message : 'Could not load dashboard data.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
    // logout is recreated on every AuthProvider render, so it is deliberately not a dependency.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reloadKey]);

  const reload = useCallback(() => setReloadKey((key) => key + 1), []);

  return { data, error, loading, reload };
};
