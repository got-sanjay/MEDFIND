import {
  BarChart3,
  ClipboardList,
  LayoutDashboard,
  LucideIcon,
  Settings,
  ShoppingBag,
  Stethoscope,
  Store,
  Users,
} from 'lucide-react';

export type AdminSectionId =
  | 'overview'
  | 'users'
  | 'pharmacies'
  | 'doctors'
  | 'prescriptions'
  | 'orders'
  | 'analytics'
  | 'settings';

export interface AdminSection {
  id: AdminSectionId;
  label: string;
  icon: LucideIcon;
  /** What the module will do once built. Shown on its placeholder page. */
  planned?: string;
}

export const ADMIN_SECTIONS: AdminSection[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'users', label: 'Users', icon: Users, planned: 'Browse, search and manage every account on the platform.' },
  { id: 'pharmacies', label: 'Pharmacies', icon: Store, planned: 'Review pharmacy licences, verify accounts and control which stores are active.' },
  { id: 'doctors', label: 'Doctors', icon: Stethoscope, planned: 'Verify doctor licences and manage hospital affiliations.' },
  { id: 'prescriptions', label: 'Prescriptions', icon: ClipboardList, planned: 'Track uploaded prescriptions, their OCR results and doctor decisions.' },
  { id: 'orders', label: 'Orders', icon: ShoppingBag, planned: 'Follow orders across pharmacies from placement to delivery.' },
  { id: 'analytics', label: 'Analytics', icon: BarChart3, planned: 'Explore longer-term trends in registrations, prescriptions and orders.' },
  { id: 'settings', label: 'Settings', icon: Settings, planned: 'Configure your administrator account and platform preferences.' },
];

export const ADMIN_HASH_PREFIX = '#/admin';
export const sectionHref = (id: AdminSectionId) => `${ADMIN_HASH_PREFIX}/${id}`;
