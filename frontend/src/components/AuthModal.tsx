import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import {
  KeyRound,
  Mail,
  User as UserIcon,
  Phone,
  Check,
  AlertCircle,
  X,
  Stethoscope,
  Building2,
  LocateFixed,
} from 'lucide-react';

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  notice?: string | null;
}

export const AuthModal: React.FC<AuthModalProps> = ({ isOpen, onClose, notice }) => {
  const { login } = useAuth();
  const [tab, setTab] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [role, setRole] = useState<'PATIENT' | 'DOCTOR' | 'PHARMACY'>('PATIENT');
  const [licenseNumber, setLicenseNumber] = useState('');
  const [specialization, setSpecialization] = useState('');
  const [hospitalName, setHospitalName] = useState('');
  const [hospitalRegistrationNumber, setHospitalRegistrationNumber] = useState('');
  const [hospitalAddress, setHospitalAddress] = useState('');
  const [hospitalContactEmail, setHospitalContactEmail] = useState('');
  const [pharmacyName, setPharmacyName] = useState('');
  const [pharmacyAddress, setPharmacyAddress] = useState('');
  const [latitude, setLatitude] = useState('');
  const [longitude, setLongitude] = useState('');
  const [otpChannel, setOtpChannel] = useState<'email' | 'sms'>('email');
  const [otpChallengeId, setOtpChallengeId] = useState<string | null>(null);
  const [otpCode, setOtpCode] = useState('');
  const [otpExpiresIn, setOtpExpiresIn] = useState<number | null>(null);
  const [resendSeconds, setResendSeconds] = useState(0);
  const [isLocating, setIsLocating] = useState(false);
  const [locationMessage, setLocationMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  useEffect(() => {
    if (resendSeconds <= 0) return;
    const timer = window.setTimeout(() => setResendSeconds((seconds) => seconds - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [resendSeconds]);

  if (!isOpen) return null;

  const detectPharmacyLocation = () => {
    setLocationMessage(null);
    if (!navigator.geolocation) {
      setLocationMessage('Location is not supported by this browser. Enter coordinates manually.');
      return;
    }

    setIsLocating(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLatitude(String(coords.latitude));
        setLongitude(String(coords.longitude));
        setLocationMessage('Location added from your device.');
        setIsLocating(false);
      },
      (error) => {
        setLocationMessage(
          error.code === error.PERMISSION_DENIED
            ? 'Location permission was denied. Allow access or enter coordinates manually.'
            : 'Could not get your location. Try again or enter coordinates manually.'
        );
        setIsLocating(false);
      },
      { enableHighAccuracy: true, maximumAge: 60_000, timeout: 10_000 }
    );
  };

  const requestRegistrationCode = async () => {
    setErrorMsg(null);
    setSuccessMsg(null);
    setLoading(true);
    try {
      const challenge = await api.requestRegistrationOtp({
        channel: otpChannel,
        email,
        phone_number: phone,
      });
      setOtpChallengeId(challenge.challenge_id);
      setOtpExpiresIn(challenge.expires_in_seconds);
      setOtpCode('');
      setResendSeconds(challenge.resend_after_seconds);
      setSuccessMsg(
        `Verification code sent to your ${otpChannel === 'email' ? 'email address' : 'phone number'}.`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to send the verification code.');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);

    if (tab === 'register' && password !== confirmPassword) {
      setErrorMsg('Passwords do not match. Re-enter your password and confirmation.');
      return;
    }

    if (tab === 'register' && !otpChallengeId) {
      await requestRegistrationCode();
      return;
    }

    setLoading(true);

    try {
      if (tab === 'login') {
        const res = await api.login(email, password);
        login(res.access_token, res.role, res.user_id, email.split('@')[0], email);
        setSuccessMsg('Authenticated successfully. Redirecting to workspace...');
        setTimeout(() => {
          onClose();
        }, 800);
      } else {
        const challengeId = otpChallengeId;
        if (!challengeId) {
          throw new Error('Send a verification code before creating your account.');
        }
        const res = await api.register({
          name,
          email,
          phone_number: phone,
          password,
          confirm_password: confirmPassword,
          role,
          otp_challenge_id: challengeId,
          otp_code: otpCode,
          ...(role === 'DOCTOR'
            ? {
                license_number: licenseNumber,
                specialization,
                hospital_name: hospitalName,
                hospital_registration_number: hospitalRegistrationNumber,
                hospital_address: hospitalAddress,
                hospital_contact_email: hospitalContactEmail,
              }
            : {}),
          ...(role === 'PHARMACY'
            ? {
                license_number: licenseNumber,
                pharmacy_name: pharmacyName,
                pharmacy_address: pharmacyAddress,
                latitude: Number(latitude),
                longitude: Number(longitude),
              }
            : {}),
        });
        login(res.access_token, res.role, res.user_id, name || email.split('@')[0], email);
        setSuccessMsg(
          role === 'PATIENT'
            ? 'Patient account registered successfully.'
            : `${role === 'DOCTOR' ? 'Doctor' : 'Pharmacy'} account submitted for verification.`
        );
        setTimeout(() => {
          onClose();
        }, 800);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="relative w-full max-w-2xl max-h-[calc(100vh-2rem)] bg-white border border-slate-200 rounded-2xl shadow-2xl overflow-y-auto">
        {/* Modal Header */}
        <div className="px-6 pt-6 pb-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
          <div>
            <span className="text-[10px] font-mono font-semibold tracking-wider text-brand-600 uppercase bg-brand-50 px-2 py-0.5 rounded border border-brand-200">
              MedBlitz account
            </span>
            <h3 className="text-xl font-serif font-bold text-slate-900 mt-1">
              {tab === 'login' ? 'Sign in' : 'Create an account'}
            </h3>
          </div>
          <button
            onClick={onClose}
            aria-label="Close authentication dialog"
            className="p-1 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tab switchers */}
        <div className="grid grid-cols-2 p-1.5 mx-6 mt-4 bg-slate-100 rounded-lg">
          <button
            type="button"
            onClick={() => setTab('login')}
            className={`py-2 text-xs font-semibold rounded-md transition-all ${
              tab === 'login' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            Authenticate User
          </button>
          <button
            type="button"
            onClick={() => setTab('register')}
            className={`py-2 text-xs font-semibold rounded-md transition-all ${
              tab === 'register' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            New Registration
          </button>
        </div>

        {/* Alert banners */}
        {notice && (
          <div className="mx-6 mt-4 p-3 bg-amber-50 border border-amber-200 rounded-lg flex items-start gap-2.5 text-xs text-amber-800">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{notice}</span>
          </div>
        )}

        {errorMsg && (
          <div className="mx-6 mt-4 p-3 bg-red-50 border border-red-200 rounded-lg flex items-start gap-2.5 text-xs text-red-700">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}

        {successMsg && (
          <div className="mx-6 mt-4 p-3 bg-brand-50 border border-brand-200 rounded-lg flex items-start gap-2.5 text-xs text-brand-700">
            <Check className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{successMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {tab === 'register' && (
            <>
              <fieldset>
                <legend className="block text-xs font-medium text-slate-700 mb-2">Register as</legend>
                <div className="grid grid-cols-3 gap-2">
                  {([
                    ['PATIENT', 'Patient', UserIcon],
                    ['DOCTOR', 'Doctor', Stethoscope],
                    ['PHARMACY', 'Pharmacy', Building2],
                  ] as const).map(([value, label, Icon]) => (
                    <button
                      type="button"
                      key={value}
                      onClick={() => setRole(value)}
                      className={`min-h-16 px-2 py-2.5 border rounded-lg flex flex-col items-center justify-center gap-1 text-xs font-semibold transition-colors ${
                        role === value
                          ? 'border-brand-500 bg-brand-50 text-brand-700'
                          : 'border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50'
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                      {label}
                    </button>
                  ))}
                </div>
              </fieldset>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  {role === 'PATIENT' ? 'Full Legal Name' : role === 'DOCTOR' ? 'Doctor Name' : 'Pharmacy Owner Name'}
                </label>
                <div className="relative">
                  <UserIcon className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
                  <input
                    type="text"
                    required
                    placeholder={role === 'DOCTOR' ? 'e.g. Dr. Rajesh Kumar' : 'Enter full name'}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Phone number</label>
                <div className="relative">
                  <Phone className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
                  <input
                    type="tel"
                    required
                    placeholder="+91 98421 00000"
                    value={phone}
                      onChange={(e) => {
                        setPhone(e.target.value);
                        setOtpChallengeId(null);
                        setOtpCode('');
                        setOtpExpiresIn(null);
                        setResendSeconds(0);
                      }}
                    className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                </div>
              </div>

              {role === 'DOCTOR' && (
                <>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Medical License Number</label>
                      <input
                        type="text"
                        required
                        placeholder="e.g. TN-MED-12345"
                        value={licenseNumber}
                        onChange={(e) => setLicenseNumber(e.target.value)}
                        className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Specialization</label>
                      <input
                        type="text"
                        required
                        placeholder="e.g. Cardiology"
                        value={specialization}
                        onChange={(e) => setSpecialization(e.target.value)}
                        className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Hospital Name</label>
                      <input
                        type="text"
                        required
                        placeholder="Hospital or clinic name"
                        value={hospitalName}
                        onChange={(e) => setHospitalName(e.target.value)}
                        className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Hospital Registration Number</label>
                      <input
                        type="text"
                        required
                        placeholder="Hospital license number"
                        value={hospitalRegistrationNumber}
                        onChange={(e) => setHospitalRegistrationNumber(e.target.value)}
                        className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">Hospital Address</label>
                    <input
                      type="text"
                      required
                      placeholder="Full hospital address"
                      value={hospitalAddress}
                      onChange={(e) => setHospitalAddress(e.target.value)}
                      className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">Hospital Contact Email</label>
                    <input
                      type="email"
                      required
                      placeholder="admin@hospital.org"
                      value={hospitalContactEmail}
                      onChange={(e) => setHospitalContactEmail(e.target.value)}
                      className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                    />
                  </div>
                </>
              )}

              {role === 'PHARMACY' && (
                <>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Pharmacy Name</label>
                      <input
                        type="text"
                        required
                        placeholder="Registered pharmacy name"
                        value={pharmacyName}
                        onChange={(e) => setPharmacyName(e.target.value)}
                        className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Pharmacy License Number</label>
                      <input
                        type="text"
                        required
                        placeholder="e.g. TN-PHARM-12345"
                        value={licenseNumber}
                        onChange={(e) => setLicenseNumber(e.target.value)}
                        className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                      />
                    </div>
                  </div>
                  <div>
                    <label htmlFor="pharmacy-address" className="block text-xs font-medium text-slate-700 mb-1">Pharmacy Address</label>
                    <input
                      id="pharmacy-address"
                      type="text"
                      required
                      placeholder="Full pharmacy address"
                      value={pharmacyAddress}
                      onChange={(e) => setPharmacyAddress(e.target.value)}
                      className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                    />
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      onClick={detectPharmacyLocation}
                      disabled={isLocating}
                      className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-brand-500/30 disabled:cursor-wait disabled:opacity-60"
                    >
                      <LocateFixed className="h-4 w-4" />
                      {isLocating ? 'Getting location…' : 'Use current location'}
                    </button>
                    {locationMessage && (
                      <span role="status" className="text-xs text-slate-600">{locationMessage}</span>
                    )}
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Latitude</label>
                      <input
                        type="number"
                        required
                        step="any"
                        min="-90"
                        max="90"
                        placeholder="11.0168"
                        value={latitude}
                        onChange={(e) => setLatitude(e.target.value)}
                        className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">Longitude</label>
                      <input
                        type="number"
                        required
                        step="any"
                        min="-180"
                        max="180"
                        placeholder="76.9558"
                        value={longitude}
                        onChange={(e) => setLongitude(e.target.value)}
                        className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                      />
                    </div>
                  </div>
                </>
              )}
            </>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Email address</label>
            <div className="relative">
              <Mail className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
              <input
                type="email"
                required
                placeholder="name@hospital.org or patient@domain.com"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  setOtpChallengeId(null);
                  setOtpCode('');
                  setOtpExpiresIn(null);
                  setResendSeconds(0);
                }}
                className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
            <div className="relative">
              <KeyRound className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
              <input
                type="password"
                required
                minLength={8}
                maxLength={64}
                autoComplete={tab === 'login' ? 'current-password' : 'new-password'}
                placeholder="At least 8 characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>
          </div>

          {tab === 'register' && (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Confirm password</label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
                  <input
                    type="password"
                    required
                    minLength={8}
                    maxLength={64}
                    autoComplete="new-password"
                    placeholder="Re-enter your password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                </div>
              </div>

              <fieldset>
                <legend className="block text-xs font-medium text-slate-700 mb-2">Send verification code by</legend>
                <div className="grid grid-cols-2 gap-2">
                  {([
                    ['email', 'Email'],
                    ['sms', 'SMS'],
                  ] as const).map(([value, label]) => (
                    <button
                      type="button"
                      key={value}
                      onClick={() => {
                        setOtpChannel(value);
                        setOtpChallengeId(null);
                        setOtpCode('');
                        setOtpExpiresIn(null);
                        setResendSeconds(0);
                        setSuccessMsg(null);
                      }}
                      className={`rounded-lg border px-3 py-2 text-sm font-medium transition-colors ${
                        otpChannel === value
                          ? 'border-brand-500 bg-brand-50 text-brand-700'
                          : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </fieldset>

              {otpChallengeId && (
                <div>
                  <label htmlFor="registration-otp" className="block text-xs font-medium text-slate-700 mb-1">
                    Verification code
                  </label>
                  <input
                    id="registration-otp"
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    pattern="[0-9]{6}"
                    maxLength={6}
                    required
                    placeholder="Enter the 6-digit code"
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
                    className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                  <p className="mt-1 text-xs text-slate-500">
                    Check your {otpChannel === 'email' ? 'email inbox' : 'SMS messages'}.
                    {otpExpiresIn !== null && ` The code expires in ${Math.ceil(otpExpiresIn / 60)} minutes.`}
                  </p>
                  <button
                    type="button"
                    onClick={() => void requestRegistrationCode()}
                    disabled={loading || resendSeconds > 0}
                    className="mt-2 text-xs font-semibold text-brand-700 underline underline-offset-2 hover:text-brand-800 disabled:cursor-not-allowed disabled:text-slate-400"
                  >
                    {resendSeconds > 0 ? `Resend code in ${resendSeconds}s` : 'Resend code'}
                  </button>
                </div>
              )}
            </>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full mt-2 py-2.5 px-4 bg-brand-600 hover:bg-brand-700 text-white font-medium text-sm rounded-lg shadow-sm hover:shadow transition-all flex items-center justify-center gap-2 disabled:opacity-50"
          >
            {loading ? (
              <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            ) : (
              <span>
                {tab === 'login'
                  ? 'Sign in'
                  : otpChallengeId
                    ? 'Verify code and create account'
                    : 'Send verification code'}
              </span>
            )}
          </button>
        </form>

        <div className="p-4 bg-slate-50 border-t border-slate-100 text-center">
          <p className="text-[11px] text-slate-500 font-mono">
            JWT standard compliance: OAuth2 Password Bearer with HMAC-SHA256
          </p>
        </div>
      </div>
    </div>
  );
};
