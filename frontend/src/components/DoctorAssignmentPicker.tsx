import React, { useEffect, useState } from 'react';
import { Check, LoaderCircle, Search, Stethoscope } from 'lucide-react';
import { api } from '../services/api';
import type { AvailableDoctor, Prescription } from '../types';

interface DoctorAssignmentPickerProps {
  prescription: Prescription;
  onAssigned: (prescription: Prescription) => void;
}

export const DoctorAssignmentPicker: React.FC<DoctorAssignmentPickerProps> = ({
  prescription,
  onAssigned,
}) => {
  const [isOpen, setIsOpen] = useState(!prescription.assigned_doctor_id);
  const [search, setSearch] = useState('');
  const [doctors, setDoctors] = useState<AvailableDoctor[]>([]);
  const [selectedDoctor, setSelectedDoctor] = useState<AvailableDoctor | null>(null);
  const [loading, setLoading] = useState(false);
  const [assigning, setAssigning] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!isOpen) return;

    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setErrorMessage('');
      try {
        const availableDoctors = await api.getAvailableDoctors(search, controller.signal);
        if (!controller.signal.aborted) setDoctors(availableDoctors);
      } catch (error) {
        if (!controller.signal.aborted) {
          setErrorMessage(error instanceof Error ? error.message : 'Could not load available doctors.');
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, search.trim() ? 200 : 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [isOpen, search, retry]);

  const assignDoctor = async () => {
    if (!selectedDoctor) return;

    setAssigning(true);
    setErrorMessage('');
    try {
      const updated = await api.assignPrescriptionDoctor(
        prescription.prescription_id,
        selectedDoctor.doctor_id,
      );
      onAssigned(updated);
      setSelectedDoctor(null);
      setIsOpen(false);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not request this doctor review.');
    } finally {
      setAssigning(false);
    }
  };

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h4 className="text-sm font-semibold text-slate-900">Choose a doctor to review</h4>
          {prescription.assigned_doctor_name ? (
            <p className="mt-1 text-xs text-slate-600">
              Review requested from {prescription.assigned_doctor_name}.
            </p>
          ) : (
            <p className="mt-1 text-xs text-slate-600">
              Choose an active, verified doctor for this readable prescription.
            </p>
          )}
        </div>
        <button
          type="button"
          className="inline-flex shrink-0 items-center justify-center rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600"
          aria-expanded={isOpen}
          onClick={() => setIsOpen((open) => !open)}
        >
          {isOpen ? 'Hide doctors' : prescription.assigned_doctor_id ? 'Change doctor' : 'Choose doctor'}
        </button>
      </div>

      {isOpen && (
        <div className="mt-4">
          <label htmlFor={`doctor-search-${prescription.prescription_id}`} className="mb-1.5 block text-xs font-medium text-slate-700">
            Search by doctor, specialty, or hospital
          </label>
          <div className="flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-100">
            <Search size={16} className="shrink-0 text-slate-500" aria-hidden="true" />
            <input
              id={`doctor-search-${prescription.prescription_id}`}
              type="search"
              value={search}
              placeholder="Doctor name or specialty"
              className="min-w-0 flex-1 border-0 bg-transparent py-2.5 text-sm text-slate-900 outline-none placeholder:text-slate-500"
              onChange={(event) => {
                setSearch(event.target.value);
                setDoctors([]);
                setSelectedDoctor(null);
              }}
            />
            {loading && <LoaderCircle size={16} className="animate-spin text-blue-700" aria-label="Loading doctors" />}
          </div>

          {errorMessage && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2" role="alert">
              <p className="text-xs text-red-700">{errorMessage}</p>
              <button
                type="button"
                className="text-xs font-semibold text-blue-700 underline underline-offset-2"
                onClick={() => {
                  if (selectedDoctor) void assignDoctor();
                  else setRetry((attempt) => attempt + 1);
                }}
              >
                {selectedDoctor ? 'Retry request' : 'Try again'}
              </button>
            </div>
          )}

          {!errorMessage && !loading && doctors.length === 0 && (
            <p className="mt-3 text-xs text-slate-600" role="status">
              {search.trim() ? 'No available doctors match your search.' : 'No active, verified doctors are available yet.'}
            </p>
          )}

          {doctors.length > 0 && (
            <ul className="mt-2 max-h-56 divide-y divide-slate-100 overflow-y-auto rounded-lg border border-slate-200 bg-white">
              {doctors.map((doctor) => {
                const isSelected = selectedDoctor?.doctor_id === doctor.doctor_id;
                const location = [doctor.hospital_name, doctor.hospital_city, doctor.hospital_state]
                  .filter(Boolean)
                  .join(', ');
                return (
                  <li key={doctor.doctor_id}>
                    <button
                      type="button"
                      className={`flex w-full items-center gap-3 px-3 py-3 text-left transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 ${
                        isSelected ? 'bg-blue-50' : 'hover:bg-slate-50'
                      }`}
                      aria-pressed={isSelected}
                      onClick={() => setSelectedDoctor(doctor)}
                    >
                      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-blue-50 text-blue-700">
                        <Stethoscope size={17} aria-hidden="true" />
                      </span>
                      <span className="min-w-0 flex-1">
                        <strong className="block truncate text-sm font-semibold text-slate-900">{doctor.name}</strong>
                        <span className="mt-0.5 block truncate text-xs text-slate-600">
                          {doctor.specialization} · {location}
                        </span>
                      </span>
                      {isSelected && <Check size={17} className="shrink-0 text-blue-700" aria-hidden="true" />}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}

          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            {selectedDoctor ? (
              <p className="text-xs text-slate-700" role="status">
                Selected: <strong>{selectedDoctor.name}</strong>
              </p>
            ) : <span />}
            <button
              type="button"
              className="rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
              disabled={!selectedDoctor || assigning}
              onClick={() => void assignDoctor()}
            >
              {assigning ? 'Requesting review…' : 'Request doctor review'}
            </button>
          </div>
        </div>
      )}
    </section>
  );
};
