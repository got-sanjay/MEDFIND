import React, { useState } from 'react';
import { Lock } from 'lucide-react';
import { AuthModal } from '../components/AuthModal';
import { Logo } from '../components/Logo';
import { Button } from '../components/ui/Button';
import { useAuth } from '../context/AuthContext';

/**
 * Renders its children only for signed-in administrators.
 * This guards the UI; the data itself is protected by require_role(["ADMIN"]) on the server.
 */
export const AdminRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, role, logout } = useAuth();
  const [signInOpen, setSignInOpen] = useState(false);

  if (isAuthenticated && role === 'ADMIN') return <>{children}</>;

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-6 bg-slate-50 px-4 text-center">
      <Logo />
      <div className="w-full max-w-sm rounded-xl border border-slate-200 bg-white p-8">
        <Lock className="mx-auto h-8 w-8 text-brand-600" aria-hidden="true" />
        <h1 className="mt-3 text-lg font-bold">Administrator access only</h1>
        <p className="mt-2 text-sm text-slate-600">
          {isAuthenticated
            ? 'You are signed in with an account that cannot open admin pages.'
            : 'Sign in with an administrator account to continue.'}
        </p>
        <div className="mt-5 flex justify-center gap-2">
          <Button variant="secondary" onClick={() => { window.location.hash = ''; }}>
            Go to home
          </Button>
          {isAuthenticated ? (
            <Button onClick={logout}>Sign out</Button>
          ) : (
            <Button onClick={() => setSignInOpen(true)}>Sign in</Button>
          )}
        </div>
      </div>
      <AuthModal isOpen={signInOpen} onClose={() => setSignInOpen(false)} />
    </div>
  );
};
