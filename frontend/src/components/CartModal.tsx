import React, { useEffect, useRef, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { DeliveryAddress, OrderRecord, PatientAddress, PatientProfile, Prescription } from '../types';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  FileCheck,
  MapPin,
  Package,
  Phone,
  ShieldCheck,
  ShoppingBag,
  Trash2,
  UploadCloud,
  UserRound,
  X,
} from 'lucide-react';
import { Logo } from './Logo';
import { DoctorAssignmentPicker } from './DoctorAssignmentPicker';

interface CartModalProps {
  isOpen: boolean;
  onClose: () => void;
}

type FulfillmentType = 'PICKUP' | 'DELIVERY';

interface DeliveryAddressOption extends DeliveryAddress {
  id: string;
  label: string;
}

interface DeliveryAddressDraft extends DeliveryAddress {
  label: string;
}

interface AddressLike {
  address_line1?: string | null;
  address_line2?: string | null;
  city?: string | null;
  state?: string | null;
  postal_code?: string | null;
}

const emptyProfile: PatientProfile = {
  user_id: 0,
  name: '',
  email: '',
  phone_number: '',
  address_line1: null,
  address_line2: null,
  city: null,
  state: null,
  postal_code: null,
};

const emptyAddressDraft: DeliveryAddressDraft = {
  label: 'Home',
  address_line1: '',
  address_line2: '',
  city: '',
  state: '',
  postal_code: '',
};

const formatCurrency = (amount: number) => `₹${amount.toFixed(2)}`;
const hasCompleteAddress = (address: AddressLike) =>
  Boolean(
    address.address_line1?.trim() &&
      address.city?.trim() &&
      address.state?.trim() &&
      address.postal_code?.trim(),
  );
const sameAddress = (left: AddressLike, right: AddressLike) => {
  const normalize = (address: AddressLike) =>
    [address.address_line1, address.address_line2, address.city, address.state, address.postal_code]
      .map((value) => value?.trim().toLowerCase() || '');
  const leftParts = normalize(left);
  const rightParts = normalize(right);
  return leftParts.every((part, index) => part === rightParts[index]);
};
const hasCompletePatientContact = (profile: PatientProfile) =>
  Boolean(profile.name.trim() && profile.phone_number.trim());

export const CartModal: React.FC<CartModalProps> = ({ isOpen, onClose }) => {
  const {
    cart,
    userEmail,
    userId,
    removeFromCart,
    updateCartQuantity,
    updateCartPharmacy,
    clearCart,
    cartTotal,
  } = useAuth();
  const [profile, setProfile] = useState<PatientProfile>(emptyProfile);
  const [savedProfile, setSavedProfile] = useState<PatientProfile>(emptyProfile);
  const [profileLoaded, setProfileLoaded] = useState(false);
  const [profileEditing, setProfileEditing] = useState(false);
  const [profileSaving, setProfileSaving] = useState(false);
  const [fulfillmentType, setFulfillmentType] = useState<FulfillmentType>('PICKUP');
  const [savedAddresses, setSavedAddresses] = useState<PatientAddress[]>([]);
  const [addressesLoaded, setAddressesLoaded] = useState(false);
  const [addressesLoading, setAddressesLoading] = useState(false);
  const [addressLoadError, setAddressLoadError] = useState<string | null>(null);
  const [selectedAddressId, setSelectedAddressId] = useState('');
  const [addingNewAddress, setAddingNewAddress] = useState(false);
  const [addressDraft, setAddressDraft] = useState<DeliveryAddressDraft>(emptyAddressDraft);
  const [addressSaving, setAddressSaving] = useState(false);
  const [prescriptions, setPrescriptions] = useState<Prescription[]>([]);
  const [prescriptionForReview, setPrescriptionForReview] = useState<Prescription | null>(null);
  const [selectedPrescriptionId, setSelectedPrescriptionId] = useState<number | null>(null);
  const [prescriptionsLoading, setPrescriptionsLoading] = useState(false);
  const [uploadingPrescription, setUploadingPrescription] = useState(false);
  const [prescriptionAcknowledged, setPrescriptionAcknowledged] = useState(false);
  const [loading, setLoading] = useState(false);
  const [orderConfirmed, setOrderConfirmed] = useState<OrderRecord | null>(null);
  const [confirmedPharmacyName, setConfirmedPharmacyName] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [noticeMessage, setNoticeMessage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const hasScheduledDrug = cart.some((item) => item.is_scheduled_drug);
  const approvedPrescriptions = prescriptions.filter((item) => item.cv_verification_status === 'PASSED');
  const pharmacy = cart[0];
  const mixedPharmacies = cart.some((item) => item.pharmacy_id !== pharmacy?.pharmacy_id);
  const addressOptions: DeliveryAddressOption[] = [
    ...(hasCompleteAddress(profile)
      ? [{
          id: 'profile',
          label: 'Profile address',
          address_line1: profile.address_line1 || '',
          address_line2: profile.address_line2,
          city: profile.city || '',
          state: profile.state || '',
          postal_code: profile.postal_code || '',
        }]
      : []),
    ...savedAddresses
      .filter((address) => !hasCompleteAddress(profile) || !sameAddress(address, profile))
      .map((address) => ({
        id: `saved:${address.address_id}`,
        label: address.label,
        address_line1: address.address_line1,
        address_line2: address.address_line2,
        city: address.city,
        state: address.state,
        postal_code: address.postal_code,
      })),
  ];
  const selectedDeliveryAddress = addressOptions.find((address) => address.id === selectedAddressId);
  const deliveryAddressComplete = addingNewAddress
    ? hasCompleteAddress(addressDraft)
    : Boolean(selectedDeliveryAddress);
  const checkoutBlockReason = !profileLoaded
    ? 'Loading patient details…'
    : loading
      ? 'Placing your order…'
      : profileSaving
        ? 'Saving patient details…'
        : profileEditing || !hasCompletePatientContact(profile)
          ? 'Save your name and contact phone number to continue.'
          : cart.length === 0
            ? 'Add a medicine to your cart before placing an order.'
            : mixedPharmacies
              ? 'Please checkout one pharmacy at a time.'
              : hasScheduledDrug && (selectedPrescriptionId === null || !prescriptionAcknowledged)
                ? 'Select an approved prescription and confirm it before placing this order.'
                : fulfillmentType === 'DELIVERY' && addressesLoading
                  ? 'Loading delivery addresses…'
                  : fulfillmentType === 'DELIVERY' && !deliveryAddressComplete
                    ? addingNewAddress
                      ? 'Enter the street address, city, state, and PIN code to continue.'
                      : 'Select a saved delivery address to continue.'
                    : null;
  const canPlaceOrder = checkoutBlockReason === null;

  useEffect(() => {
    if (!isOpen) return;

    let active = true;
    setErrorMessage(null);
    setNoticeMessage(null);
    setOrderConfirmed(null);
    setPrescriptionForReview(null);
    setPrescriptionAcknowledged(false);
    setProfileLoaded(false);
    setProfileEditing(false);
    setSavedAddresses([]);
    setAddressesLoaded(false);
    setAddressesLoading(true);
    setAddressLoadError(null);
    setSelectedAddressId('');
    setAddingNewAddress(false);
    setAddressDraft(emptyAddressDraft);

    api.getPatientProfile()
      .then((result) => {
        if (!active) return;
        setProfile(result);
        setSavedProfile(result);
        setProfileEditing(!hasCompletePatientContact(result));
        setProfileLoaded(true);
      })
      .catch((error: unknown) => {
        if (!active) return;
        const message = error instanceof Error ? error.message : 'Could not load patient details.';
        const fallbackProfile = { ...emptyProfile, user_id: userId, email: userEmail };
        setProfile(fallbackProfile);
        setSavedProfile(fallbackProfile);
        setProfileEditing(true);
        setProfileLoaded(true);
        setErrorMessage(
          message.includes('(404)') || message.toLowerCase().includes('not found')
            ? 'No saved patient profile was found. Enter your details below to continue.'
            : `Could not load saved patient details. Enter them below and save to continue. ${message}`,
        );
      });

    api.getPatientAddresses()
      .then((addresses) => {
        if (active) setSavedAddresses(addresses);
      })
      .catch((error: unknown) => {
        if (active) {
          setAddressLoadError(
            error instanceof Error ? error.message : 'Could not load saved delivery addresses.',
          );
        }
      })
      .finally(() => {
        if (active) {
          setAddressesLoading(false);
          setAddressesLoaded(true);
        }
      });

    return () => {
      active = false;
    };
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || !profileLoaded || !addressesLoaded || selectedAddressId) return;
    if (hasCompleteAddress(profile)) {
      setSelectedAddressId('profile');
    } else if (savedAddresses.length > 0) {
      setSelectedAddressId(`saved:${savedAddresses[0].address_id}`);
    } else {
      setSelectedAddressId('new');
      setAddingNewAddress(true);
    }
  }, [isOpen, profileLoaded, addressesLoaded, selectedAddressId, profile, savedAddresses]);

  useEffect(() => {
    if (!isOpen || !hasScheduledDrug) {
      setPrescriptions([]);
      setSelectedPrescriptionId(null);
      return;
    }

    let active = true;
    setPrescriptionsLoading(true);
    api.getPrescriptions()
      .then((list) => {
        if (!active) return;
        const approved = list.filter((item) => item.cv_verification_status === 'PASSED');
        setPrescriptions(approved);
        setSelectedPrescriptionId((current) =>
          current && approved.some((item) => item.prescription_id === current)
            ? current
            : approved[0]?.prescription_id ?? null,
        );
      })
      .catch((error: unknown) => {
        if (active) {
          setErrorMessage(error instanceof Error ? error.message : 'Could not load approved prescriptions.');
        }
      })
      .finally(() => {
        if (active) setPrescriptionsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [isOpen, hasScheduledDrug]);

  if (!isOpen) return null;

  const updateProfileField = (field: keyof PatientProfile, value: string) => {
    setProfile((current) => ({ ...current, [field]: value }));
  };

  const persistProfile = async (): Promise<PatientProfile | null> => {
    if (profile.name.trim().length < 2) {
      setErrorMessage('Enter your full name before continuing.');
      return null;
    }
    if (profile.phone_number.trim().length < 7) {
      setErrorMessage('Enter a valid contact phone number before continuing.');
      return null;
    }
    setProfileSaving(true);
    setErrorMessage(null);
    try {
      const saved = await api.updatePatientProfile({
        name: profile.name.trim(),
        phone_number: profile.phone_number.trim(),
        address_line1: profile.address_line1?.trim() || null,
        address_line2: profile.address_line2?.trim() || null,
        city: profile.city?.trim() || null,
        state: profile.state?.trim() || null,
        postal_code: profile.postal_code?.trim() || null,
      });
      setProfile(saved);
      setSavedProfile(saved);
      setProfileEditing(false);
      const hasDraftAddress = [
        addressDraft.address_line1,
        addressDraft.address_line2,
        addressDraft.city,
        addressDraft.state,
        addressDraft.postal_code,
      ].some((value) => value?.trim());
      if (selectedAddressId === 'new' && !hasDraftAddress && hasCompleteAddress(saved)) {
        setSelectedAddressId('profile');
        setAddingNewAddress(false);
      }
      setNoticeMessage('Patient details saved to your account.');
      return saved;
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not save your patient details.');
      return null;
    } finally {
      setProfileSaving(false);
    }
  };

  const updateAddressDraft = (field: keyof DeliveryAddressDraft, value: string) => {
    setAddressDraft((current) => ({ ...current, [field]: value }));
  };

  const saveNewAddress = async () => {
    if (!hasCompleteAddress(addressDraft)) {
      setErrorMessage('Enter the street address, city, state, and PIN code before saving.');
      return;
    }

    setAddressSaving(true);
    setErrorMessage(null);
    setNoticeMessage(null);
    try {
      const saved = await api.createPatientAddress({
        label: addressDraft.label.trim() || 'Home',
        address_line1: addressDraft.address_line1.trim(),
        address_line2: addressDraft.address_line2?.trim() || null,
        city: addressDraft.city.trim(),
        state: addressDraft.state.trim(),
        postal_code: addressDraft.postal_code.trim(),
      });
      setSavedAddresses((current) => [saved, ...current]);
      setSelectedAddressId(`saved:${saved.address_id}`);
      setAddingNewAddress(false);
      setAddressDraft(emptyAddressDraft);
      setNoticeMessage('Delivery address saved to your address book.');
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not save this delivery address.');
    } finally {
      setAddressSaving(false);
    }
  };

  const handlePrescriptionUpload = async (file: File | undefined) => {
    if (!file) return;
    setUploadingPrescription(true);
    setErrorMessage(null);
    setNoticeMessage(null);
    try {
      const uploaded = await api.uploadPrescription(file);
      setPrescriptions((current) => [uploaded, ...current]);
      if (uploaded.cv_verification_status === 'PASSED') {
        setSelectedPrescriptionId(uploaded.prescription_id);
        setNoticeMessage(`Prescription #${uploaded.prescription_id} passed verification and is ready to attach.`);
      } else if (uploaded.cv_verification_status === 'PENDING') {
        setPrescriptionForReview(uploaded);
        setNoticeMessage(`Prescription #${uploaded.prescription_id} is ready for a doctor to review.`);
      } else {
        setPrescriptionForReview(null);
        setNoticeMessage(
          `Prescription #${uploaded.prescription_id} was uploaded. It must pass verification before a scheduled medicine can be ordered.`,
        );
      }
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not upload this prescription.');
    } finally {
      setUploadingPrescription(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleCheckout = async () => {
    setErrorMessage(null);
    setNoticeMessage(null);

    if (cart.length === 0 || !pharmacy) return;
    if (mixedPharmacies) {
      setErrorMessage('Please reserve medicines from one pharmacy at a time.');
      return;
    }
    if (hasScheduledDrug && (!selectedPrescriptionId || !prescriptionAcknowledged)) {
      setErrorMessage('Select an approved prescription and confirm it is available for pharmacy verification.');
      return;
    }

    setLoading(true);
    try {
      if (profileEditing) {
        const saved = await persistProfile();
        if (!saved) return;
      }

      let orderDeliveryAddress: DeliveryAddress | undefined = selectedDeliveryAddress;
      if (fulfillmentType === 'DELIVERY' && addingNewAddress) {
        if (!hasCompleteAddress(addressDraft)) {
          setErrorMessage('Enter the street address, city, state, and PIN code before placing this order.');
          return;
        }
        setAddressSaving(true);
        const savedAddress = await api.createPatientAddress({
          label: addressDraft.label.trim() || 'Home',
          address_line1: addressDraft.address_line1.trim(),
          address_line2: addressDraft.address_line2?.trim() || null,
          city: addressDraft.city.trim(),
          state: addressDraft.state.trim(),
          postal_code: addressDraft.postal_code.trim(),
        });
        orderDeliveryAddress = savedAddress;
        setSavedAddresses((current) => [savedAddress, ...current]);
        setSelectedAddressId(`saved:${savedAddress.address_id}`);
        setAddingNewAddress(false);
        setAddressDraft(emptyAddressDraft);
        setAddressSaving(false);
      }

      if (fulfillmentType === 'DELIVERY' && !orderDeliveryAddress) {
        setErrorMessage('Select or enter a complete delivery address before placing this order.');
        return;
      }

      const order = await api.createOrder({
        pharmacy_id: pharmacy.pharmacy_id,
        fulfillment_type: fulfillmentType,
        delivery_address: fulfillmentType === 'DELIVERY'
          ? {
              address_line1: orderDeliveryAddress?.address_line1 || '',
              address_line2: orderDeliveryAddress?.address_line2 || null,
              city: orderDeliveryAddress?.city || '',
              state: orderDeliveryAddress?.state || '',
              postal_code: orderDeliveryAddress?.postal_code || '',
            }
          : null,
        prescription_id: hasScheduledDrug ? selectedPrescriptionId : null,
        items: cart.map((item) => ({ medicine_id: item.medicine_id, quantity: item.quantity })),
      });

      setConfirmedPharmacyName(pharmacy.pharmacy_name);
      setOrderConfirmed(order);
      clearCart();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not place this order.');
    } finally {
      setAddressSaving(false);
      setLoading(false);
    }
  };

  const closeCheckout = () => {
    setOrderConfirmed(null);
    setProfile(emptyProfile);
    setSavedProfile(emptyProfile);
    setProfileLoaded(false);
    setSavedAddresses([]);
    setSelectedAddressId('');
    setAddingNewAddress(false);
    setAddressDraft(emptyAddressDraft);
    setErrorMessage(null);
    setNoticeMessage(null);
    setConfirmedPharmacyName(null);
    onClose();
  };

  return (
    <div className="cart-checkout-overlay">
      <div className="cart-checkout-page">
        <header className="checkout-topbar">
          <a href="/" className="checkout-brand" aria-label="MedBlitz home">
            <Logo size="sm" showSubtitle={false} inverse />
          </a>
          <div className="checkout-topbar-title"><ShoppingBag size={15} /> Order Section</div>
          <button type="button" className="checkout-back-button" onClick={closeCheckout}>
            <ArrowLeft size={14} /> Back to results
          </button>
        </header>

        {orderConfirmed ? (
          <section className="checkout-confirmation">
            <span className="checkout-section-label">ORDER SAVED</span>
            <CheckCircle2 className="checkout-success-icon" size={46} />
            <h1>Order #{orderConfirmed.order_id} confirmed</h1>
            <p>
              Your {orderConfirmed.fulfillment_type === 'DELIVERY' ? 'delivery order' : 'pickup reservation'} has been placed.
              {' '}Track its progress from Order status.
            </p>
            <div className="checkout-confirmation-details">
              <span>Pharmacy</span><strong>{confirmedPharmacyName || `#${orderConfirmed.pharmacy_id}`}</strong>
              <span>Fulfillment</span><strong>{orderConfirmed.fulfillment_type || 'PICKUP'}</strong>
              {orderConfirmed.delivery_address && <><span>Delivery address</span><strong>{orderConfirmed.delivery_address}</strong></>}
              <span>Total</span><strong>{formatCurrency(Number(orderConfirmed.total_amount))}</strong>
              <span>Prescription</span>
              <strong>{orderConfirmed.prescription_id ? `Rx #${orderConfirmed.prescription_id}` : 'Not required'}</strong>
            </div>
            <button type="button" onClick={closeCheckout} className="checkout-primary-button">Done</button>
          </section>
        ) : (
          <main className="checkout-content">
            <div className="checkout-page-heading">
              <div>
                <span>REVIEW AND COMPLETE YOUR ORDER</span>
                <h1>Almost there</h1>
              </div>
              {/* <div className="checkout-steps" aria-label="Checkout sections">
                <span className="current">1. Details</span><span>2. Prescription</span><span>3. Summary</span>
              </div> */}
            </div>

            {errorMessage && (
              <div role="alert" className="checkout-alert">
                <AlertTriangle size={16} /><span>{errorMessage}</span>
              </div>
            )}
            {noticeMessage && (
              <div role="status" className="checkout-notice">
                <Check size={15} /><span>{noticeMessage}</span>
              </div>
            )}

            {cart.length === 0 ? (
              <section className="checkout-empty">
                <Package size={32} />
                <h2>Your cart is empty</h2>
                <p>Find a medicine nearby and reserve it to start your order.</p>
                <button type="button" onClick={closeCheckout} className="checkout-primary-button">Back to medicines</button>
              </section>
            ) : (
              <>
                <div className="checkout-top-sections">
                  <section className="checkout-section">
                    <div className="checkout-section-heading">
                      <span className="checkout-section-number">SECTION 1</span>
                      <h2>1. Pharmacy &amp; patient details</h2>
                    </div>
                    <div className="checkout-detail-card">
                      <div className="checkout-pharmacy-summary">
                        <div className="checkout-card-icon"><MapPin size={20} /></div>
                        <div>
                          <span>Selected pharmacy</span>
                          <strong>{pharmacy?.pharmacy_name || 'Pharmacy unavailable'}</strong>
                          <small>{pharmacy?.pharmacy_address || 'Order fulfilled by this pharmacy'}</small>
                        </div>
                      </div>
                      <div className="checkout-divider" />
                      <div className="checkout-patient-heading">
                        <div><UserRound size={15} /><strong>Patient details</strong></div>
                        {profileLoaded && !profileEditing && (
                          <button type="button" onClick={() => setProfileEditing(true)}>Edit details</button>
                        )}
                      </div>

                      {!profileLoaded ? (
                        <p className="checkout-muted">Loading patient details…</p>
                      ) : profileEditing ? (
                        <>
                          <div className="checkout-profile-incomplete" role="status">
                            <AlertTriangle size={14} />
                            <span>Patient profile incomplete. Enter your contact details and address to continue.</span>
                          </div>
                          <div className="checkout-profile-form">
                            <label>
                              Full name
                              <input required value={profile.name} onChange={(event) => updateProfileField('name', event.target.value)} autoComplete="name" />
                            </label>
                            <label>
                              Phone number
                              <input required value={profile.phone_number} onChange={(event) => updateProfileField('phone_number', event.target.value)} autoComplete="tel" />
                            </label>
                            <label className="checkout-profile-full">
                              Email
                              <input value={profile.email} readOnly />
                            </label>
                            <label className="checkout-profile-full">
                              Default delivery address (optional)
                              <input
                                value={profile.address_line1 || ''}
                                onChange={(event) => updateProfileField('address_line1', event.target.value)}
                                autoComplete="street-address"
                                placeholder="House / flat number, street and area"
                              />
                            </label>
                            <label className="checkout-profile-full">
                              Landmark / area (optional)
                              <input
                                value={profile.address_line2 || ''}
                                onChange={(event) => updateProfileField('address_line2', event.target.value)}
                                autoComplete="address-line2"
                                placeholder="Nearby landmark"
                              />
                            </label>
                            <label>
                              City
                              <input value={profile.city || ''} onChange={(event) => updateProfileField('city', event.target.value)} autoComplete="address-level2" />
                            </label>
                            <label>
                              State
                              <input value={profile.state || ''} onChange={(event) => updateProfileField('state', event.target.value)} autoComplete="address-level1" />
                            </label>
                            <label>
                              PIN code
                              <input value={profile.postal_code || ''} onChange={(event) => updateProfileField('postal_code', event.target.value)} autoComplete="postal-code" inputMode="numeric" />
                            </label>
                            <div className="checkout-profile-actions">
                              {hasCompletePatientContact(savedProfile) && (
                                <button
                                  type="button"
                                  onClick={() => {
                                    setProfile(savedProfile);
                                    setProfileEditing(false);
                                  }}
                                >
                                  Cancel
                                </button>
                              )}
                              <button
                                type="button"
                                onClick={persistProfile}
                                disabled={profileSaving}
                              >
                                {profileSaving ? 'Saving…' : 'Save details'}
                              </button>
                            </div>
                          </div>
                        </>
                      ) : (
                        <div className="checkout-patient-summary">
                          <div><UserRound size={14} /><span>{profile.name}</span></div>
                          <div><Phone size={14} /><span>{profile.phone_number}</span></div>
                          <div><span className="checkout-email-icon">@</span><span>{profile.email}</span></div>
                          <div className="checkout-address-summary">
                            <MapPin size={14} />
                            <span>
                              {[profile.address_line1, profile.address_line2, profile.city, profile.state, profile.postal_code].filter(Boolean).join(', ')}
                            </span>
                          </div>
                        </div>
                      )}
                    </div>

                    <div className="checkout-fulfillment">
                      <span>How would you like to receive your order?</span>
                      <div className="checkout-fulfillment-options">
                        <button
                          type="button"
                          className={fulfillmentType === 'PICKUP' ? 'selected' : ''}
                          onClick={() => setFulfillmentType('PICKUP')}
                        >
                          <Package size={15} /><span><strong>Pick up</strong><small>Collect at pharmacy</small></span>
                        </button>
                        <button
                          type="button"
                          className={fulfillmentType === 'DELIVERY' ? 'selected' : ''}
                          onClick={() => {
                            setFulfillmentType('DELIVERY');
                            if (!selectedDeliveryAddress && !addingNewAddress) {
                              setSelectedAddressId('new');
                              setAddingNewAddress(true);
                            }
                          }}
                        >
                          <ShoppingBag size={15} /><span><strong>Delivery</strong><small>Choose an address</small></span>
                        </button>
                      </div>
                    </div>

                    {fulfillmentType === 'DELIVERY' && (
                      <div className="checkout-delivery-address">
                        <label className="checkout-address-select">
                          Delivery address
                          <select
                            value={addingNewAddress ? 'new' : selectedAddressId}
                            onChange={(event) => {
                              const value = event.target.value;
                              setSelectedAddressId(value);
                              setAddingNewAddress(value === 'new');
                            }}
                            disabled={addressesLoading}
                          >
                            <option value="new">Add a new address…</option>
                            {addressOptions.map((address) => (
                              <option key={address.id} value={address.id}>
                                {address.label} · {address.address_line1} · {address.city}
                              </option>
                            ))}
                          </select>
                        </label>

                        {addressLoadError && (
                          <p role="status" className="checkout-address-load-error">
                            Could not load saved addresses. You can still add a new one. {addressLoadError}
                          </p>
                        )}

                        {addressesLoading ? (
                          <p className="checkout-muted">Loading saved addresses…</p>
                        ) : addingNewAddress ? (
                          <div className="checkout-new-address-form">
                            <label>
                              Address label
                              <input
                                value={addressDraft.label}
                                onChange={(event) => updateAddressDraft('label', event.target.value)}
                                placeholder="Home, work, etc."
                              />
                            </label>
                            <label className="checkout-profile-full">
                              Full address
                              <input
                                value={addressDraft.address_line1}
                                onChange={(event) => updateAddressDraft('address_line1', event.target.value)}
                                autoComplete="street-address"
                                placeholder="House / flat number, street and area"
                              />
                            </label>
                            <label className="checkout-profile-full">
                              Landmark / area (optional)
                              <input
                                value={addressDraft.address_line2 || ''}
                                onChange={(event) => updateAddressDraft('address_line2', event.target.value)}
                                autoComplete="address-line2"
                                placeholder="Nearby landmark"
                              />
                            </label>
                            <label>
                              City
                              <input
                                value={addressDraft.city}
                                onChange={(event) => updateAddressDraft('city', event.target.value)}
                                autoComplete="address-level2"
                              />
                            </label>
                            <label>
                              State
                              <input
                                value={addressDraft.state}
                                onChange={(event) => updateAddressDraft('state', event.target.value)}
                                autoComplete="address-level1"
                              />
                            </label>
                            <label>
                              PIN code
                              <input
                                value={addressDraft.postal_code}
                                onChange={(event) => updateAddressDraft('postal_code', event.target.value)}
                                autoComplete="postal-code"
                                inputMode="numeric"
                              />
                            </label>
                            <button
                              type="button"
                              className="checkout-save-address-button"
                              onClick={saveNewAddress}
                              disabled={addressSaving || !hasCompleteAddress(addressDraft)}
                            >
                              {addressSaving ? 'Saving address…' : 'Save address'}
                            </button>
                          </div>
                        ) : selectedDeliveryAddress ? (
                          <div className="checkout-selected-address">
                            <MapPin size={14} />
                            <span>
                              {[selectedDeliveryAddress.address_line1, selectedDeliveryAddress.address_line2, selectedDeliveryAddress.city, selectedDeliveryAddress.state, selectedDeliveryAddress.postal_code]
                                .filter(Boolean)
                                .join(', ')}
                            </span>
                          </div>
                        ) : (
                          <p className="checkout-muted">No saved delivery address. Choose “Add a new address” to continue.</p>
                        )}
                      </div>
                    )}
                  </section>

                  <section className={`checkout-section ${hasScheduledDrug ? 'prescription-required' : ''}`}>
                    <div className="checkout-section-heading">
                      <span className="checkout-section-number">SECTION 2</span>
                      <h2>2. Prescriptions</h2>
                    </div>
                    <div className="checkout-prescription-card">
                      {hasScheduledDrug ? (
                        <>
                          <div className="checkout-prescription-status">
                            <AlertTriangle size={17} />
                            <div>
                              <strong>Prescription required</strong>
                              <span>At least one item in this cart is a scheduled medicine.</span>
                            </div>
                          </div>
                          <div className="checkout-prescription-medicines">
                            {cart.filter((item) => item.is_scheduled_drug).map((item) => (
                              <span key={`${item.medicine_id}-${item.pharmacy_id}`}>{item.brand_name} · {item.strength}</span>
                            ))}
                          </div>
                          <div className="checkout-prescription-upload">
                            <input
                              ref={fileInputRef}
                              type="file"
                              accept=".jpg,.jpeg,.png,.pdf,.webp"
                              className="checkout-hidden-input"
                              onChange={(event) => handlePrescriptionUpload(event.target.files?.[0])}
                            />
                            <button
                              type="button"
                              className="checkout-upload-button"
                              onClick={() => fileInputRef.current?.click()}
                              disabled={uploadingPrescription}
                            >
                              {uploadingPrescription ? <span className="checkout-spinner" /> : <UploadCloud size={19} />}
                              {uploadingPrescription ? 'Uploading prescription…' : 'Upload a prescription'}
                              <small>JPG, PNG, WEBP or PDF</small>
                            </button>
                          </div>
                          {prescriptionForReview && (
                            <DoctorAssignmentPicker
                              key={prescriptionForReview.prescription_id}
                              prescription={prescriptionForReview}
                              onAssigned={(updated) => {
                                setPrescriptionForReview(updated);
                                setPrescriptions((current) =>
                                  current.map((prescription) =>
                                    prescription.prescription_id === updated.prescription_id
                                      ? updated
                                      : prescription,
                                  ),
                                );
                                setNoticeMessage(`Review requested from ${updated.assigned_doctor_name}.`);
                              }}
                            />
                          )}
                          <label className="checkout-prescription-select">
                            Select an approved prescription
                            {prescriptionsLoading ? (
                              <span className="checkout-muted">Loading approved prescriptions…</span>
                            ) : approvedPrescriptions.length > 0 ? (
                              <select
                                value={selectedPrescriptionId ?? ''}
                                onChange={(event) => setSelectedPrescriptionId(Number(event.target.value))}
                              >
                                {approvedPrescriptions.map((item) => (
                                  <option key={item.prescription_id} value={item.prescription_id}>
                                    Rx #{item.prescription_id} · {item.detected_hospital_name || item.detected_doctor_reg || 'Verified prescription'}
                                  </option>
                                ))}
                              </select>
                            ) : (
                              <span className="checkout-no-prescription">
                                No approved prescriptions found. Upload one and wait for verification before ordering scheduled medicines.
                              </span>
                            )}
                          </label>
                          <label className="checkout-prescription-confirm">
                            <input
                              type="checkbox"
                              checked={prescriptionAcknowledged}
                              onChange={(event) => setPrescriptionAcknowledged(event.target.checked)}
                            />
                            <span>I confirm this prescription is mine and available for pharmacy verification.</span>
                          </label>
                        </>
                      ) : (
                        <div className="checkout-no-prescription-required">
                          <span><Check size={15} /></span>
                          <div><strong>No prescription required</strong><small>All items in your cart are general medicines.</small></div>
                        </div>
                      )}
                    </div>
                  </section>
                </div>

                <section className="checkout-section checkout-summary-section">
                  <div className="checkout-section-heading">
                    <span className="checkout-section-number">SECTION 3</span>
                    <h2>3. Order summary &amp; complete booking</h2>
                  </div>
                  <div className="checkout-summary-card">
                    <div className="checkout-summary-items">
                      <div className="checkout-summary-title"><ShoppingBag size={15} /><strong>Checkout cart</strong></div>
                      <div className="checkout-cart-lines">
                        {cart.map((item) => (
                          <div className="checkout-cart-line" key={`${item.medicine_id}-${item.pharmacy_id}`}>
                            <div className="checkout-medicine-icon"><Package size={17} /></div>
                            <div className="checkout-cart-medicine">
                              <strong>{item.brand_name}</strong>
                              <label className="checkout-cart-pharmacy">
                                Pharmacy
                                <select
                                  value={item.pharmacy_id}
                                  onChange={(event) => {
                                    const option = item.pharmacy_options?.find(
                                      (candidate) => candidate.pharmacy_id === Number(event.target.value),
                                    );
                                    if (option) updateCartPharmacy(item.medicine_id, item.pharmacy_id, option);
                                  }}
                                >
                                  {(item.pharmacy_options?.length
                                    ? item.pharmacy_options
                                    : [{
                                        pharmacy_id: item.pharmacy_id,
                                        pharmacy_name: item.pharmacy_name,
                                        pharmacy_address: item.pharmacy_address,
                                        unit_price: item.unit_price,
                                        stock_quantity: item.stock_quantity,
                                        distance_km: 0,
                                      }]
                                  ).map((option) => (
                                    <option key={option.pharmacy_id} value={option.pharmacy_id}>
                                      {option.pharmacy_name} · {formatCurrency(option.unit_price)} · {option.stock_quantity} in stock
                                    </option>
                                  ))}
                                </select>
                              </label>
                              <span className="checkout-cart-quantity">
                                Qty
                                <input
                                  type="number"
                                  min={1}
                                  max={item.stock_quantity}
                                  value={item.quantity}
                                  aria-label={`Quantity for ${item.brand_name}`}
                                  onChange={(event) => {
                                    const quantity = Number(event.target.value);
                                    if (Number.isInteger(quantity) && quantity > 0) {
                                      updateCartQuantity(item.medicine_id, item.pharmacy_id, quantity);
                                    }
                                  }}
                                />
                                <small>of {item.stock_quantity} in stock</small>
                              </span>
                            </div>
                            <strong className="checkout-line-total">{formatCurrency(item.unit_price * item.quantity)}</strong>
                            <button
                              type="button"
                              aria-label={`Remove ${item.brand_name}`}
                              className="checkout-remove-item"
                              onClick={() => removeFromCart(item.medicine_id, item.pharmacy_id)}
                            >
                              <Trash2 size={14} />
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="checkout-totals">
                      <div><span>Subtotal</span><strong>{formatCurrency(cartTotal)}</strong></div>
                      <div><span>Estimated tax</span><strong>{formatCurrency(0)}</strong></div>
                      <div className="checkout-grand-total"><span>TOTAL</span><strong>{formatCurrency(cartTotal)}</strong></div>
                    </div>

                    <div className="checkout-submit-area">
                      <div className="checkout-submit-note">
                        <ShieldCheck size={15} />
                        <span>Confirm your order details before submitting.</span>
                      </div>
                      <button
                        type="button"
                        onClick={handleCheckout}
                        disabled={!canPlaceOrder}
                        className="checkout-primary-button"
                      >
                        {loading ? (
                          <><span className="checkout-spinner" /> Placing order…</>
                        ) : (
                          <>
                            {fulfillmentType === 'DELIVERY' ? 'Authorize & Confirm Delivery' : 'Authorize & Confirm Order for Pickup'}
                            <ArrowRight size={15} />
                          </>
                        )}
                      </button>
                      {checkoutBlockReason && (
                        <small className="checkout-inline-warning" role="status">
                          {checkoutBlockReason}
                        </small>
                      )}
                    </div>
                  </div>
                </section>
              </>
            )}
          </main>
        )}
      </div>
    </div>
  );
};
