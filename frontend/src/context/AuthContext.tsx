import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { CartItem, PharmacyOption, UserRole } from '../types';
import { getAuthToken, setAuthData, clearAuthData, SESSION_EXPIRED_EVENT } from '../services/api';

interface AuthContextType {
  token: string | null;
  role: UserRole | null;
  userName: string;
  userEmail: string;
  userId: number;
  isAuthenticated: boolean;
  login: (token: string, role: UserRole, userId: number, name: string, email: string) => void;
  logout: () => void;
  cart: CartItem[];
  addToCart: (item: Omit<CartItem, 'quantity'>, quantity?: number) => void;
  updateCartQuantity: (medicine_id: number, pharmacy_id: number, quantity: number) => void;
  updateCartPharmacy: (medicine_id: number, pharmacy_id: number, pharmacy: PharmacyOption) => void;
  removeFromCart: (medicine_id: number, pharmacy_id?: number) => void;
  clearCart: () => void;
  cartTotal: number;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const validRoles: UserRole[] = ['PATIENT', 'DOCTOR', 'PHARMACY', 'ADMIN'];

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const storedToken = getAuthToken();
  const storedRole = localStorage.getItem('medfinder_role') as UserRole | null;
  const authenticated = Boolean(
    storedToken && !storedToken.startsWith('demo-') && storedRole && validRoles.includes(storedRole)
  );
  if (!authenticated && (storedToken || storedRole)) clearAuthData();

  const [token, setToken] = useState<string | null>(authenticated ? storedToken : null);
  const [role, setRole] = useState<UserRole | null>(authenticated ? storedRole : null);
  const [userName, setUserName] = useState<string>(authenticated ? localStorage.getItem('medfinder_name') || '' : '');
  const [userEmail, setUserEmail] = useState<string>(authenticated ? localStorage.getItem('medfinder_email') || '' : '');
  const [userId, setUserId] = useState<number>(authenticated ? Number(localStorage.getItem('medfinder_user_id')) || 0 : 0);
  const [cart, setCart] = useState<CartItem[]>([]);

  const login = (newToken: string, newRole: UserRole, newUserId: number, newName: string, newEmail: string) => {
    setToken(newToken);
    setRole(newRole);
    setUserId(newUserId);
    setUserName(newName);
    setUserEmail(newEmail);
    setAuthData(newToken, newRole, newUserId, newName, newEmail);
  };

  const logout = useCallback(() => {
    setToken(null);
    setRole(null);
    setUserName('');
    setUserEmail('');
    setUserId(0);
    setCart([]);
    clearAuthData();
  }, []);

  useEffect(() => {
    window.addEventListener(SESSION_EXPIRED_EVENT, logout);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, logout);
  }, [logout]);

  const addToCart = (item: Omit<CartItem, 'quantity'>, quantity = 1) => {
    setCart((prev) => {
      const existing = prev.find(
        (i) => i.medicine_id === item.medicine_id && i.pharmacy_id === item.pharmacy_id
      );
      if (existing) {
        return prev.map((i) =>
          i.medicine_id === item.medicine_id && i.pharmacy_id === item.pharmacy_id
            ? { ...i, quantity: Math.min(i.stock_quantity, i.quantity + quantity) }
            : i
        );
      }
      return [...prev, { ...item, quantity }];
    });
  };

  const updateCartQuantity = (medicine_id: number, pharmacy_id: number, quantity: number) => {
    setCart((prev) =>
      prev.map((item) =>
        item.medicine_id === medicine_id && item.pharmacy_id === pharmacy_id
          ? { ...item, quantity: Math.min(item.stock_quantity, Math.max(1, Math.floor(quantity))) }
          : item
      )
    );
  };

  const updateCartPharmacy = (medicine_id: number, pharmacy_id: number, pharmacy: PharmacyOption) => {
    setCart((prev) =>
      prev.map((item) =>
        item.medicine_id === medicine_id && item.pharmacy_id === pharmacy_id
          ? {
              ...item,
              pharmacy_id: pharmacy.pharmacy_id,
              pharmacy_name: pharmacy.pharmacy_name,
              pharmacy_address: pharmacy.pharmacy_address,
              unit_price: pharmacy.unit_price,
              stock_quantity: pharmacy.stock_quantity,
              quantity: Math.min(item.quantity, pharmacy.stock_quantity),
            }
          : item
      )
    );
  };

  const removeFromCart = (medicine_id: number, pharmacy_id?: number) => {
    setCart((prev) =>
      prev.filter(
        (item) =>
          item.medicine_id !== medicine_id ||
          (pharmacy_id !== undefined && item.pharmacy_id !== pharmacy_id)
      )
    );
  };

  const clearCart = () => {
    setCart([]);
  };

  const cartTotal = cart.reduce((acc, item) => acc + item.unit_price * item.quantity, 0);

  return (
    <AuthContext.Provider
      value={{
        token,
        role,
        userName,
        userEmail,
        userId,
        isAuthenticated: !!token,
        login,
        logout,
        cart,
        addToCart,
        updateCartQuantity,
        updateCartPharmacy,
        removeFromCart,
        clearCart,
        cartTotal,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
