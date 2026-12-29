export interface Organization {
  id: string;
  name: string;
  type: "AGENT" | "DISTRIBUTOR" | "PHARMACY" | "ADMIN";
  fabricMspId?: string | null;
}

export interface User {
  id: string;
  email: string;
  fullName: string;
  role: "AGENT" | "DISTRIBUTOR" | "PHARMACY" | "ADMIN";
  isActive?: boolean;
  organization?: Organization | null;
}

export interface Medicine {
  id: string;
  regNo: string;
  genericName: string;
  brandName: string;
  dosage?: string | null;
  packSize?: string | null;
  packType?: string | null;
  manufacturer: string;
  country: string;
  localAgent?: string | null;
  regDate?: string | null;
  regStatus: string;
}

export interface AIAnalysisRecord {
  id: string;
  isolationForestScore: number;
  autoencoderError: number;
  combinedScore: number;
  thresholdUsed: number;
  isSuspicious: boolean;
  explanation?: string | null;
  reviewDecision?: string | null;
  reviewNotes?: string | null;
}

export interface TransactionRecord {
  id: string;
  txCode: string;
  regNo: string;
  batchNumber: string;
  expiryDate: string;
  gtin?: string | null;
  quantity: number;
  unitPrice: string | number;
  totalPrice: string | number;
  senderOrgId: string;
  receiverOrgId: string;
  transactionDate: string;
  status: string;
  senderConfirmed: boolean;
  receiverConfirmed: boolean;
  receivedQuantity?: number | null;
  discrepancyNote?: string | null;
  fabricTxId?: string | null;
  medicine?: { regNo: string; brandName: string; genericName: string };
  senderOrg?: { id: string; name: string; type: string };
  receiverOrgIdRel?: { id: string; name: string; type: string };
  aiAnalysis?: AIAnalysisRecord | null;
}

export interface StockRecord {
  id: string;
  organizationId: string;
  regNo: string;
  batchNumber: string;
  expiryDate: string;
  availableQty: number;
  lastUpdated: string;
  medicine?: { regNo: string; brandName: string; genericName: string; manufacturer: string };
  organization?: { id: string; name: string; type: string };
}

export async function apiUpload<T>(path: string, formData: FormData): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const res = await fetch(path, { method: "POST", headers, body: formData });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Upload failed (${res.status})`);
  }
  return data as T;
}

const TOKEN_KEY = "pharmachain_jwt";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data as T;
}
