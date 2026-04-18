import { useState, useEffect, createContext, useContext } from 'react';

type AuthContextType = {
  isAuthenticated: boolean;
  login: () => void;
  logout: () => void;
  isReady: boolean;
};

const AuthContext = createContext<AuthContextType | null>(null);

const API_BASE =
  typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE_URL
    ? String(import.meta.env.VITE_API_BASE_URL).replace(/\/$/, '')
    : 'http://localhost:5000';

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isReady, setIsReady] = useState(false);

  useEffect(() => {
    // Validate against the server — this works with both cookie-based and
    // localStorage-based tokens (jwt_util reads both).
    const token = localStorage.getItem('speakstride_token');
    const legacy = localStorage.getItem('speakcoach_auth');

    if (!token && legacy !== 'true') {
      // No local token — try cookie-based auth via /me
      fetch(`${API_BASE}/api/auth/me`, {
        credentials: 'include',
      })
        .then((r) => {
          setIsAuthenticated(r.ok);
        })
        .catch(() => setIsAuthenticated(false))
        .finally(() => setIsReady(true));
    } else {
      setIsAuthenticated(true);
      setIsReady(true);
    }
  }, []);

  const login = () => {
    localStorage.setItem('speakcoach_auth', 'true');
    setIsAuthenticated(true);
  };

  const logout = () => {
    const token = localStorage.getItem('speakstride_token');
    const refreshToken = localStorage.getItem('speakstride_refresh_token');

    void fetch(`${API_BASE}/api/auth/logout`, {
      method: 'POST',
      credentials: 'include',   // clears HttpOnly cookies server-side
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(refreshToken ? { refresh_token: refreshToken } : {}),
    })
      .catch(() => undefined)
      .finally(() => {
        localStorage.removeItem('speakcoach_auth');
        localStorage.removeItem('speakstride_token');
        localStorage.removeItem('speakstride_refresh_token');
        setIsAuthenticated(false);
      });
  };

  return (
    <AuthContext.Provider value={{ isAuthenticated, login, logout, isReady }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within AuthProvider');
  return context;
}
