import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Search, ShieldCheck, Building2, Globe, Pill, LogIn, LayoutDashboard } from "lucide-react";
import { apiFetch, Medicine } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface MedicineListResponse {
  items: Medicine[];
  pagination: { page: number; limit: number; total: number; totalPages: number };
}

interface FilterResponse {
  totalMedicines: number;
  manufacturers: string[];
  countries: string[];
}

export default function PublicCataloguePage() {
  const { user } = useAuth();
  const [q, setQ] = useState("");
  const [manufacturer, setManufacturer] = useState("");
  const [country, setCountry] = useState("");
  const [page, setPage] = useState(1);

  const [data, setData] = useState<MedicineListResponse | null>(null);
  const [filters, setFilters] = useState<FilterResponse>({ totalMedicines: 0, manufacturers: [], countries: [] });
  const [selected, setSelected] = useState<Medicine | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<FilterResponse>("/api/medicines/filters")
      .then(setFilters)
      .catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    setError(null);
    const params = new URLSearchParams({ page: String(page), limit: "15" });
    if (q.trim()) params.set("q", q.trim());
    if (manufacturer) params.set("manufacturer", manufacturer);
    if (country) params.set("country", country);

    apiFetch<MedicineListResponse>(`/api/medicines?${params.toString()}`)
      .then(setData)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [q, manufacturer, country, page]);

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-teal-600 text-white">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-slate-900">PharmaChain AI</h1>
              <p className="text-xs text-slate-500">Public NMRA Medicine Registration Catalogue</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-lg bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-700"
              >
                <LayoutDashboard className="h-4 w-4" />
                Go to Dashboard ({user.role})
              </Link>
            ) : (
              <Link
                to="/login"
                className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
              >
                <LogIn className="h-4 w-4" />
                Portal Login
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <div className="mb-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-xl font-semibold text-slate-900">Registered Medicine Search</h2>
              <p className="text-sm text-slate-500">
                Verify Sri Lankan NMRA registered medicines by brand, generic name, or registration number ({filters.totalMedicines.toLocaleString()} records loaded).
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <div className="relative md:col-span-2">
              <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={q}
                onChange={(e) => {
                  setQ(e.target.value);
                  setPage(1);
                }}
                placeholder="Search brand, generic name, or Reg No (e.g., M014753)..."
                className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-teal-500 focus:outline-none"
              />
            </div>

            <select
              value={manufacturer}
              onChange={(e) => {
                setManufacturer(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
            >
              <option value="">All Manufacturers</option>
              {filters.manufacturers.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>

            <select
              value={country}
              onChange={(e) => {
                setCountry(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
            >
              <option value="">All Countries</option>
              {filters.countries.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            Error loading medicines: {error}
          </div>
        )}

        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Reg No</th>
                  <th className="px-4 py-3">Brand Name</th>
                  <th className="px-4 py-3">Generic Name</th>
                  <th className="px-4 py-3">Manufacturer</th>
                  <th className="px-4 py-3">Country</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                      Loading NMRA medicine catalogue...
                    </td>
                  </tr>
                ) : !data || data.items.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                      No matching medicines found.
                    </td>
                  </tr>
                ) : (
                  data.items.map((med) => (
                    <tr
                      key={med.id}
                      onClick={() => setSelected(med)}
                      className="cursor-pointer transition hover:bg-teal-50/50"
                    >
                      <td className="px-4 py-3 font-mono text-xs font-semibold text-teal-700">{med.regNo}</td>
                      <td className="px-4 py-3 font-medium text-slate-900">{med.brandName}</td>
                      <td className="max-w-xs truncate px-4 py-3 text-slate-600">{med.genericName}</td>
                      <td className="px-4 py-3 text-slate-600">{med.manufacturer}</td>
                      <td className="px-4 py-3 text-slate-600">{med.country}</td>
                      <td className="px-4 py-3">
                        <span className="inline-flex rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
                          {med.regStatus}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {data && (
            <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-sm text-slate-600">
              <span>
                Page {data.pagination.page} of {data.pagination.totalPages} ({data.pagination.total.toLocaleString()} results)
              </span>
              <div className="flex gap-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="rounded-md border border-slate-300 px-3 py-1 disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  disabled={page >= data.pagination.totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded-md border border-slate-300 px-3 py-1 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      </main>

      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-start justify-between">
              <div className="flex items-center gap-2">
                <Pill className="h-5 w-5 text-teal-600" />
                <h3 className="text-lg font-bold text-slate-900">{selected.brandName}</h3>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="rounded-md px-2 py-1 text-sm text-slate-500 hover:bg-slate-100"
              >
                Close
              </button>
            </div>
            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <dt className="text-xs text-slate-500">Registration No</dt>
                <dd className="font-mono font-semibold text-teal-700">{selected.regNo}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Status</dt>
                <dd className="font-medium text-emerald-700">{selected.regStatus}</dd>
              </div>
              <div className="col-span-2">
                <dt className="text-xs text-slate-500">Generic Name</dt>
                <dd className="text-slate-900">{selected.genericName}</dd>
              </div>
              <div>
                <dt className="flex items-center gap-1 text-xs text-slate-500">
                  <Building2 className="h-3 w-3" /> Manufacturer
                </dt>
                <dd className="text-slate-900">{selected.manufacturer}</dd>
              </div>
              <div>
                <dt className="flex items-center gap-1 text-xs text-slate-500">
                  <Globe className="h-3 w-3" /> Country
                </dt>
                <dd className="text-slate-900">{selected.country}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Dosage / Pack</dt>
                <dd className="text-slate-900">
                  {[selected.dosage, selected.packSize, selected.packType].filter(Boolean).join(" | ") || "N/A"}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Local Agent / Reg Date</dt>
                <dd className="text-slate-900">
                  {[selected.localAgent, selected.regDate].filter(Boolean).join(" | ") || "N/A"}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      )}
    </div>
  );
}
