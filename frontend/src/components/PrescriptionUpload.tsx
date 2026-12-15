import React, { useState, useEffect, useRef } from 'react';
import { api } from '../services/api';
import { Prescription } from '../types';
import { DoctorAssignmentPicker } from './DoctorAssignmentPicker';
import {
  UploadCloud,
  FileCheck,
  AlertOctagon,
  Clock,
  Building2,
  Stethoscope,
  Scan,
  ShieldCheck,
  Sparkles,
  ExternalLink,
} from 'lucide-react';

export const PrescriptionUpload: React.FC = () => {
  const [prescriptions, setPrescriptions] = useState<Prescription[]>([]);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [latestProcessed, setLatestProcessed] = useState<Prescription | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const loadPrescriptions = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const data = await api.getPrescriptions();
      setPrescriptions(data);
    } catch (e) {
      setErrorMessage(e instanceof Error ? e.message : 'Could not load prescriptions.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPrescriptions();
  }, []);

  const handleFileDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleUpload(e.dataTransfer.files[0]);
    }
  };

  const handleUpload = async (file: File) => {
    setSelectedFile(file);
    setUploading(true);
    setErrorMessage(null);
    try {
      const res = await api.uploadPrescription(file);
      setLatestProcessed(res);
      setPrescriptions((prev) => [res, ...prev]);
    } catch (e) {
      setErrorMessage(e instanceof Error ? e.message : 'Prescription upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleDoctorAssigned = (updated: Prescription) => {
    setLatestProcessed(updated);
    setPrescriptions((current) =>
      current.map((prescription) =>
        prescription.prescription_id === updated.prescription_id ? updated : prescription,
      ),
    );
  };

  return (
    <div className="space-y-6">
      {errorMessage && (
        <div role="alert" className="rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">
          {errorMessage}
        </div>
      )}
      {/* Upload Zone & OCR Telemetry */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left upload card */}
        <div className="lg:col-span-5 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-[10px] font-mono font-bold tracking-widest text-brand-700 bg-brand-50 px-2 py-0.5 rounded border border-brand-200 uppercase">
                Prescription submission
              </span>
              <span className="text-[10px] font-mono text-slate-400">Endpoint: POST /api/v1/prescriptions</span>
            </div>
            <h2 className="text-xl font-serif font-bold text-slate-900">
              Prescription Upload Sandbox
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Upload a prescription for local text extraction and clinician review. OCR does not identify or verify medicines; a clinician must check the result.
            </p>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleFileDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`mt-6 border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-all ${
                dragActive
                  ? 'border-brand-500 bg-brand-50/50'
                  : 'border-slate-300 hover:border-brand-400 bg-slate-50/50 hover:bg-slate-50'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".jpg,.jpeg,.png,.pdf,.webp"
                className="hidden"
                onChange={(e) => {
                  if (e.target.files && e.target.files[0]) {
                    handleUpload(e.target.files[0]);
                  }
                }}
              />
              <div className="w-12 h-12 mx-auto rounded-full bg-brand-100 flex items-center justify-center text-brand-700 mb-3">
                <UploadCloud className="w-6 h-6" />
              </div>
              <p className="text-xs font-semibold text-slate-800">
                Click to browse or drag & drop prescription
              </p>
              <p className="text-[11px] text-slate-500 mt-1 font-mono">
                JPG, PNG, WEBP or PDF · up to 10 MB · printed text works best
              </p>
            </div>
          </div>

          <div className="mt-4 pt-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
            <span className="flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-brand-600" />
              HIPAA & TN-MCI Reg Compliant
            </span>
            <span className="font-mono text-[10px]">OCR runs locally on the backend</span>
          </div>
        </div>

        {/* Right OCR Live Breakdown Card */}
        <div id="prescription-review-panel" className="lg:col-span-7 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <Scan className="w-4 h-4 text-brand-600" />
              <h3 className="text-sm font-semibold text-slate-900 font-serif">Upload status</h3>
            </div>
            {uploading ? (
              <span className="inline-flex items-center gap-1.5 text-xs font-mono text-brand-600">
                <Sparkles className="w-3.5 h-3.5 animate-spin" />
                Uploading prescription…
              </span>
            ) : latestProcessed?.cv_confidence_score != null ? (
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-brand-50 text-brand-700 border border-brand-200">
                OCR Confidence: {Number.isFinite(Number(latestProcessed.cv_confidence_score))
                  ? `${Number(latestProcessed.cv_confidence_score).toFixed(1)}%`
                  : 'Not available'}
              </span>
            ) : latestProcessed ? (
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-brand-50 text-brand-700 border border-brand-200">
                Saved · {latestProcessed.cv_verification_status.replace(/_/g, ' ')}
              </span>
            ) : (
              <span className="text-xs text-slate-400 font-mono">Awaiting Upload</span>
            )}
          </div>

          {uploading ? (
            <div className="py-16 flex flex-col items-center justify-center text-center space-y-3">
              <div className="w-9 h-9 border-3 border-brand-500 border-t-transparent rounded-full animate-spin" />
              <div>
                <p className="text-xs font-semibold text-slate-800">Uploading and reading prescription</p>
                <p className="text-[11px] text-slate-400 font-mono">Running local OCR on the MedBlitz backend…</p>
              </div>
            </div>
          ) : latestProcessed ? (
            <div className="mt-4 space-y-4">
              {/* Status Header */}
              <div className="flex items-center justify-between p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                <div>
                  <span className="text-[10px] font-mono text-slate-500 uppercase">Verification Engine Status</span>
                  <div className="flex items-center gap-2 mt-0.5">
                    {latestProcessed.cv_verification_status === 'PASSED' && (
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-brand-700 bg-brand-100/70 px-2 py-0.5 rounded border border-brand-300">
                        <FileCheck className="w-3.5 h-3.5 text-brand-600" />
                        PASSED VERIFICATION
                      </span>
                    )}
                    {latestProcessed.cv_verification_status === 'PENDING' && (
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-700 bg-amber-100/70 px-2 py-0.5 rounded border border-amber-300">
                        <Clock className="w-3.5 h-3.5 text-amber-600" />
                        READY FOR DOCTOR REVIEW
                      </span>
                    )}
                    {latestProcessed.cv_verification_status === 'FLAGGED_SUSPICIOUS' && (
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-rose-700 bg-rose-100/70 px-2 py-0.5 rounded border border-rose-300">
                        <AlertOctagon className="w-3.5 h-3.5 text-rose-600" />
                        FLAGGED SUSPICIOUS
                      </span>
                    )}
                    {latestProcessed.cv_verification_status === 'UNREADABLE' && (
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-700 bg-amber-50 px-2 py-0.5 rounded border border-amber-200">
                        NO READABLE TEXT FOUND
                      </span>
                    )}
                    <span className="text-xs font-mono text-slate-500">Rx #{latestProcessed.prescription_id}</span>
                  </div>
                </div>

                <span className="text-xs font-mono text-slate-400">{latestProcessed.uploaded_at}</span>
              </div>

              {latestProcessed.cv_verification_status === 'PENDING' && (
                <DoctorAssignmentPicker
                  key={latestProcessed.prescription_id}
                  prescription={latestProcessed}
                  onAssigned={handleDoctorAssigned}
                />
              )}

              {/* Extracted Entity Badges */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="p-3 bg-slate-50/70 rounded-lg border border-slate-200">
                  <div className="flex items-center gap-1.5 text-xs text-slate-500 mb-1">
                    <Stethoscope className="w-3.5 h-3.5 text-brand-600" />
                    <span>Doctor registration number</span>
                  </div>
                  <p className="text-xs font-mono font-bold text-slate-800">
                    {latestProcessed.detected_doctor_reg || 'Not automatically identified'}
                  </p>
                </div>

                <div className="p-3 bg-slate-50/70 rounded-lg border border-slate-200">
                  <div className="flex items-center gap-1.5 text-xs text-slate-500 mb-1">
                    <Building2 className="w-3.5 h-3.5 text-brand-600" />
                    <span>Hospital / clinic</span>
                  </div>
                  <p className="text-xs font-semibold text-slate-800 truncate">
                    {latestProcessed.detected_hospital_name || 'Not automatically identified'}
                  </p>
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-3">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-800">Medication details detected</span>
                  <span className="text-[10px] font-mono text-slate-500">OCR text · review required</span>
                </div>
                {latestProcessed.parsed_medications.length > 0 ? (
                  <ul className="space-y-2">
                    {latestProcessed.parsed_medications.map((medication, index) => (
                      <li
                        key={`${medication.source_text}-${index}`}
                        className="rounded-md border border-slate-100 bg-slate-50 px-3 py-2"
                      >
                        <p className="text-xs font-semibold text-slate-900">
                          {medication.medicine_name}
                          {medication.strength && (
                            <span className="ml-2 font-mono font-normal text-slate-600">
                              {medication.strength}
                            </span>
                          )}
                        </p>
                        {medication.directions && (
                          <p className="mt-1 text-[11px] text-slate-600">{medication.directions}</p>
                        )}
                        <details className="mt-1 text-[10px] text-slate-500">
                          <summary className="cursor-pointer">Original OCR lines</summary>
                          <p className="mt-1 whitespace-pre-line">{medication.source_text}</p>
                        </details>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-slate-500">
                    No medication lines could be identified. Check the original prescription and OCR text below.
                  </p>
                )}
                <p className="mt-2 text-[10px] text-amber-700">
                  Unclear medicine names and directions are preserved for review, not automatically corrected.
                </p>
              </div>

              {latestProcessed.parsed_advice.length > 0 && (
                <div className="rounded-lg border border-slate-200 bg-white p-3">
                  <span className="text-xs font-semibold text-slate-800">Additional advice detected</span>
                  <ul className="mt-2 list-inside list-disc space-y-1 text-xs text-slate-600">
                    {latestProcessed.parsed_advice.map((advice, index) => (
                      <li key={`${advice}-${index}`}>{advice}</li>
                    ))}
                  </ul>
                </div>
              )}

              <details className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <summary className="cursor-pointer text-xs font-semibold text-slate-700">
                  View full raw OCR text
                </summary>
                <pre className="mt-3 whitespace-pre-wrap break-words text-xs text-slate-600">
                  {latestProcessed.cv_extracted_text || 'No text extracted from current file buffer.'}
                </pre>
              </details>
            </div>
          ) : (
            <div className="py-14 text-center text-slate-400 space-y-2">
              <Scan className="w-10 h-10 mx-auto text-slate-300 stroke-[1.5]" />
              <p className="text-xs font-medium text-slate-600">No prescription uploaded yet</p>
              <p className="text-[11px] text-slate-400 max-w-xs mx-auto">
                Upload a prescription to review its saved status and any details returned by the backend.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Historical Prescriptions Registry */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-lg font-serif font-bold text-slate-900">Your prescriptions</h3>
            <p className="text-xs text-slate-500">
              Only prescriptions with <span className="font-semibold text-brand-700">PASSED</span> status can be attached when ordering Scheduled Drugs.
            </p>
          </div>
          <button
            onClick={loadPrescriptions}
            className="text-xs font-mono text-brand-700 hover:underline"
          >
            Refresh Registry
          </button>
        </div>

        <div className="divide-y divide-slate-100">
          {prescriptions.map((rx) => (
            <div
              key={rx.prescription_id}
              className="py-3.5 flex flex-col md:flex-row md:items-center justify-between gap-3 hover:bg-slate-50/80 px-2 rounded-lg transition-colors"
            >
              <div className="flex items-start gap-3">
                <div className="w-12 h-12 rounded-lg bg-slate-100 border border-slate-200 overflow-hidden shrink-0 flex items-center justify-center">
                  {rx.image_url.startsWith('http') || rx.image_url.startsWith('blob:') ? (
                    <img src={rx.image_url} alt="Prescription" className="w-full h-full object-cover" />
                  ) : (
                    <FileCheck className="w-5 h-5 text-slate-400" />
                  )}
                </div>

                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold font-mono text-slate-900">Rx #{rx.prescription_id}</span>
                    {rx.cv_verification_status === 'PASSED' && (
                      <span className="text-[10px] font-mono font-bold text-brand-700 bg-brand-50 px-2 py-0.5 rounded border border-brand-200">
                        PASSED
                      </span>
                    )}
                    {rx.cv_verification_status === 'PENDING' && (
                      <span className="text-[10px] font-mono font-bold text-amber-700 bg-amber-50 px-2 py-0.5 rounded border border-amber-200">
                        PENDING REVIEW
                      </span>
                    )}
                    {rx.cv_verification_status === 'FLAGGED_SUSPICIOUS' && (
                      <span className="text-[10px] font-mono font-bold text-rose-700 bg-rose-50 px-2 py-0.5 rounded border border-rose-200">
                        FLAGGED
                      </span>
                    )}
                    {rx.cv_verification_status === 'UNREADABLE' && (
                      <span className="text-[10px] font-mono font-bold text-slate-700 bg-slate-100 px-2 py-0.5 rounded border border-slate-300">
                        UNREADABLE
                      </span>
                    )}
                  </div>

                  <p className="text-xs text-slate-600 mt-0.5 line-clamp-1">{rx.cv_extracted_text}</p>
                  <div className="flex items-center gap-3 mt-1 text-[11px] font-mono text-slate-400">
                    <span>Reg: {rx.detected_doctor_reg || 'N/A'}</span>
                    <span>•</span>
                    <span>Hospital: {rx.detected_hospital_name || 'N/A'}</span>
                    <span>•</span>
                    <span>{rx.uploaded_at}</span>
                  </div>
                  {rx.assigned_doctor_name && (
                    <p className="mt-1 text-[11px] text-slate-600">
                      Review requested from {rx.assigned_doctor_name}
                    </p>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0 md:self-center">
                {rx.cv_verification_status === 'PENDING' && (
                  <button
                    type="button"
                    onClick={() => {
                      setLatestProcessed(rx);
                      window.requestAnimationFrame(() => {
                        document.getElementById('prescription-review-panel')?.scrollIntoView({
                          behavior: 'smooth',
                          block: 'start',
                        });
                      });
                    }}
                    className="px-3 py-1.5 text-xs font-semibold text-blue-700 bg-blue-50 border border-blue-200 rounded-lg hover:bg-blue-100 flex items-center gap-1.5"
                  >
                    <Stethoscope className="w-3.5 h-3.5" />
                    {rx.assigned_doctor_id ? 'Change doctor' : 'Choose doctor'}
                  </button>
                )}
                <button
                  onClick={() => setLatestProcessed(rx)}
                  className="px-3 py-1.5 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 flex items-center gap-1.5"
                >
                  <Scan className="w-3.5 h-3.5 text-brand-600" />
                  Inspect Telemetry
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
