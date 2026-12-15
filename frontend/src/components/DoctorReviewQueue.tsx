import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { Prescription } from '../types';
import {
  CheckCircle2,
  XCircle,
  Stethoscope,
  Building2,
  FileText,
  AlertTriangle,
  Eye,
  Check,
  X,
  UserCheck,
} from 'lucide-react';

interface DoctorReviewQueueProps {
  view: 'VERIFY' | 'HISTORY';
}

const formatConfidenceScore = (score: number | string | null | undefined): string => {
  if (score == null) return 'Not provided';

  const numericScore = typeof score === 'number' ? score : Number(score);
  return Number.isFinite(numericScore) ? `${numericScore.toFixed(0)}%` : 'Not provided';
};

export const DoctorReviewQueue: React.FC<DoctorReviewQueueProps> = ({ view }) => {
  const [prescriptions, setPrescriptions] = useState<Prescription[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [selectedRx, setSelectedRx] = useState<Prescription | null>(null);
  const [rejectModalOpen, setRejectModalOpen] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  const loadPrescriptions = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const data = await api.getPrescriptions({ reviewedByMe: view === 'HISTORY' });
      setPrescriptions(data);
      setSelectedRx((current) =>
        data.find((prescription) => prescription.prescription_id === current?.prescription_id)
        ?? data[0]
        ?? null,
      );
    } catch (e) {
      setErrorMessage(e instanceof Error ? e.message : 'Could not load prescriptions.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPrescriptions();
  }, [view]);

  const handleApprove = async (rxId: number) => {
    try {
      const updated = await api.verifyPrescription(rxId, 'APPROVED', 'Prescription approved after clinical review.');
      setActionSuccess(`Prescription #${rxId} passed validation.`);
      setPrescriptions((prev) =>
        prev.map((p) => (p.prescription_id === rxId ? updated : p))
      );
      if (selectedRx?.prescription_id === rxId) {
        setSelectedRx(updated);
      }
      setTimeout(() => setActionSuccess(null), 3000);
    } catch (e) {
      setErrorMessage(e instanceof Error ? e.message : 'Could not approve this prescription.');
    }
  };

  const handleRejectConfirm = async () => {
    if (!selectedRx || !rejectReason.trim()) return;
    try {
      const updated = await api.verifyPrescription(selectedRx.prescription_id, 'REJECTED', rejectReason);
      setActionSuccess(`Prescription #${selectedRx.prescription_id} rejected with remarks.`);
      setPrescriptions((prev) =>
        prev.map((p) => (p.prescription_id === selectedRx.prescription_id ? updated : p))
      );
      setSelectedRx(updated);
      setRejectModalOpen(false);
      setRejectReason('');
      setTimeout(() => setActionSuccess(null), 3000);
    } catch (e) {
      setErrorMessage(e instanceof Error ? e.message : 'Could not reject this prescription.');
    }
  };

  const filtered = view === 'VERIFY'
    ? prescriptions.filter((p) => p.cv_verification_status !== 'PASSED')
    : prescriptions.filter((p) => p.cv_verification_status !== 'PENDING');
  const selectedVerification = selectedRx?.verification_logs[selectedRx.verification_logs.length - 1];

  return (
    <div className="space-y-6">
      {errorMessage && (
        <div role="alert" className="rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">
          {errorMessage}
        </div>
      )}
      {/* Top Banner & Telemetry */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-100">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-[10px] font-mono font-bold tracking-widest text-brand-700 bg-brand-50 px-2 py-0.5 rounded border border-brand-200 uppercase">
                Clinical Governance Portal
              </span>
              <span className="text-xs font-mono text-slate-400">PATCH /api/v1/prescriptions/&#123;id&#125;/verifications</span>
            </div>
            <h2 className="text-2xl font-serif font-bold text-slate-900 mt-1">
              {view === 'VERIFY' ? 'Prescription Verification' : 'Prescription Review History'}
            </h2>
            <p className="text-xs text-slate-500">
              Review patient-submitted prescriptions, record a decision, and revisit completed reviews.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs font-mono text-slate-500">
              {view === 'VERIFY' ? 'Awaiting your review' : 'Previously reviewed prescriptions'}
            </span>
          </div>
        </div>

        {/* Action success alert */}
        {actionSuccess && (
          <div className="mt-4 p-3 bg-brand-50 border border-brand-200 rounded-xl flex items-center gap-2 text-xs text-brand-800 font-semibold animate-in fade-in">
            <Check className="w-4 h-4 text-brand-600 shrink-0" />
            <span>{actionSuccess}</span>
          </div>
        )}
      </div>

      {/* Main Review Grid: List + Detail Lightbox */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left: Queue Listing */}
        <div className="lg:col-span-5 space-y-3">
          <div className="text-xs font-mono text-slate-400 uppercase tracking-wider px-1">
            Submitted Prescriptions
          </div>

          {filtered.length === 0 ? (
            <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-slate-400">
              <UserCheck className="w-8 h-8 mx-auto text-brand-500 mb-2" />
              <p className="text-xs font-semibold text-slate-700">Audit queue is clear</p>
              <p className="text-[11px] text-slate-400 mt-1">
                All patient uploads have been classified or verified by clinicians.
              </p>
            </div>
          ) : (
            filtered.map((item) => (
              <div
                key={item.prescription_id}
                onClick={() => setSelectedRx(item)}
                className={`p-4 bg-white border rounded-xl cursor-pointer transition-all ${
                  selectedRx?.prescription_id === item.prescription_id
                    ? 'border-brand-500 shadow-md ring-1 ring-brand-500'
                    : 'border-slate-200 hover:border-slate-300'
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-slate-900">Rx #{item.prescription_id}</span>
                    {item.cv_verification_status === 'PENDING' && (
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200 font-bold">
                        PENDING REVIEW
                      </span>
                    )}
                    {item.cv_verification_status === 'PASSED' && (
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-brand-50 text-brand-700 border border-brand-200 font-bold">
                        VERIFIED
                      </span>
                    )}
                    {(item.cv_verification_status === 'FLAGGED_SUSPICIOUS' || item.cv_verification_status === 'UNREADABLE') && (
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200 font-bold">
                        FLAGGED
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] font-mono text-slate-400">{item.uploaded_at.split('T')[0]}</span>
                </div>

                <p className="text-xs text-slate-600 mt-2 line-clamp-2">{item.cv_extracted_text}</p>

                <div className="mt-3 pt-2.5 border-t border-slate-100 flex items-center justify-between text-[11px] font-mono text-slate-500">
                  <span className="truncate max-w-[180px]">{item.detected_hospital_name || 'Hospital unlisted'}</span>
                  <span>Confidence: {formatConfidenceScore(item.cv_confidence_score)}</span>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Right: Detailed Inspection Lightbox & Decision Matrix */}
        <div className="lg:col-span-7 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm sticky top-4">
          {selectedRx ? (
            <div className="space-y-5">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div>
                  <span className="text-[10px] font-mono text-slate-400 uppercase">Prescription details</span>
                  <h3 className="text-lg font-serif font-bold text-slate-900">
                    Prescription #{selectedRx.prescription_id}
                  </h3>
                </div>

                <div className="flex items-center gap-2">
                  <span className="text-xs font-mono text-slate-500">Doctor Reg:</span>
                  <span className="text-xs font-mono font-bold text-brand-800 bg-brand-50 px-2 py-0.5 rounded border border-brand-200">
                    {selectedRx.detected_doctor_reg || 'N/A'}
                  </span>
                </div>
              </div>

              {/* High-res Image Preview */}
              <div className="relative rounded-xl overflow-hidden border border-slate-200 bg-slate-950 flex items-center justify-center max-h-80 group">
                {selectedRx.image_url.toLowerCase().endsWith('.pdf') ? (
                  <iframe
                    src={selectedRx.image_url}
                    title={`Prescription ${selectedRx.prescription_id}`}
                    className="h-80 w-full bg-white"
                  />
                ) : (
                  <img
                    src={selectedRx.image_url}
                    alt={`Prescription ${selectedRx.prescription_id}`}
                    className="h-80 w-full object-contain"
                  />
                )}
              </div>

              {/* Extraction Details */}
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                  <span className="text-slate-400 font-mono block text-[10px]">ISSUING CLINIC / HOSPITAL</span>
                  <span className="font-semibold text-slate-800 mt-0.5 block truncate">
                    {selectedRx.detected_hospital_name || 'Hospital Details Unavailable'}
                  </span>
                </div>
                <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                  <span className="text-slate-400 font-mono block text-[10px]">REVIEW STATUS</span>
                  <span className="font-semibold text-brand-700 mt-0.5 block">
                    {selectedRx.cv_verification_status.replace(/_/g, ' ')}
                  </span>
                </div>
              </div>

              {/* OCR transcription text */}
              <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200">
                <div className="flex items-center justify-between text-[11px] text-slate-500 font-mono mb-1">
                  <span>TRANSCRIPTION FEED</span>
                  <FileText className="w-3.5 h-3.5" />
                </div>
                <p className="text-xs text-slate-700 font-mono whitespace-pre-line leading-relaxed">
                  {selectedRx.cv_extracted_text || 'No machine-readable text found on prescription.'}
                </p>
                {selectedVerification?.remarks && (
                  <div className="mt-2 pt-2 border-t border-slate-200 text-xs text-slate-600">
                    <span className="font-bold text-slate-800">Doctor Remarks: </span>
                    <span>{selectedVerification.remarks}</span>
                  </div>
                )}
              </div>

              {/* Clinical Decision Buttons */}
              {view === 'VERIFY' && (
              <div className="pt-2 flex items-center gap-3">
                <button
                  onClick={() => handleApprove(selectedRx.prescription_id)}
                  disabled={selectedRx.cv_verification_status === 'PASSED'}
                  className="flex-1 py-2.5 px-4 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center justify-center gap-2 disabled:opacity-40"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Approve Prescription</span>
                </button>

                <button
                  onClick={() => setRejectModalOpen(true)}
                  disabled={selectedRx.cv_verification_status === 'FLAGGED_SUSPICIOUS'}
                  className="flex-1 py-2.5 px-4 bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center justify-center gap-2 disabled:opacity-40"
                >
                  <XCircle className="w-4 h-4" />
                  <span>Reject with Remarks</span>
                </button>
              </div>
              )}
            </div>
          ) : (
            <div className="py-20 text-center text-slate-400">
              <Stethoscope className="w-10 h-10 mx-auto text-slate-300 mb-2" />
              <p className="text-xs font-semibold text-slate-600">Select a prescription to inspect</p>
            </div>
          )}
        </div>
      </div>

      {/* Reject Remarks Modal */}
      {rejectModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="w-full max-w-md bg-white border border-slate-200 rounded-2xl shadow-xl p-6">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2 text-rose-600">
                <AlertTriangle className="w-5 h-5" />
                <h3 className="font-serif font-bold text-slate-900 text-base">Rejection Clinical Remarks</h3>
              </div>
              <button
                onClick={() => setRejectModalOpen(false)}
                className="text-slate-400 hover:text-slate-600"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <p className="text-xs text-slate-500 mt-3">
              Provide clinical feedback explaining why this document cannot be authorized for scheduled drug dispensation.
            </p>

            <div className="mt-4">
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Mandatory Rejection Remarks
              </label>
              <textarea
                rows={4}
                required
                placeholder="e.g. Doctor registration number cannot be validated against TN Medical Council database; dosage exceeds safe clinical thresholds."
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                className="w-full p-3 text-xs border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-rose-500/20 focus:border-rose-500 font-mono"
              />
            </div>

            <div className="mt-5 flex items-center gap-3">
              <button
                type="button"
                onClick={() => setRejectModalOpen(false)}
                className="flex-1 py-2 px-3 border border-slate-200 text-slate-600 text-xs font-semibold rounded-lg hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={!rejectReason.trim()}
                onClick={handleRejectConfirm}
                className="flex-1 py-2 px-3 bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold rounded-lg disabled:opacity-40"
              >
                Confirm Rejection
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
