import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';

export interface Agreement {
  id: number; version: number; brand_terms: string; review_days: number; expenses_policy: string;
  published: boolean; published_at: string | null; content_hash: string; intact: boolean;
  full_text: string;
}
export interface Opportunity {
  id: number; title: string; description: string; acceptance_criteria: string; pay_cents: number;
  kind: 'paid' | 'volunteer'; requirements: string; time_commitment: string;
  is_open: boolean; brand: { id: number; name: string; nonprofit: boolean };
  agreement_version: number | null; agreement?: Agreement;
}
export interface Contribution {
  id: number; opportunity: { id: number; title: string; brand: string; kind: 'paid' | 'volunteer' };
  contributor: { id: number; name: string; contact: string }; work: string; pay_cents: number;
  status: 'submitted' | 'accepted' | 'rejected' | 'auto_accepted' | 'no_response'; reason: string;
  submitted_at: string; deadline: string; decided_at: string | null; paid_at: string | null;
  payment_reference: string; agreement_version: number;
}
export interface OptIn {
  id: number; brand: string; brand_id: number; version: number; agreement_id: number;
  accepted_at: string; withdrawn_at: string | null;
}
export interface Contributor {
  id: number; name: string; contact: string; optins: OptIn[]; contributions: Contribution[];
  owed_cents: number; paid_cents: number;
}
export interface Brand {
  id: number; name: string; description: string; contact: string; nonprofit: boolean;
  nonprofit_basis: string; agreements: Agreement[];
  opportunities: Opportunity[]; contributions: Contribution[]; owed_cents: number; paid_cents: number;
}

export function explain(e: unknown): string {
  if (e instanceof HttpErrorResponse) {
    return e.error?.error ?? `Request failed (${e.status}). Is the Django server running?`;
  }
  return String(e);
}

export const STATUS: Record<string, string> = {
  submitted: 'Waiting for a decision', accepted: 'Accepted: payment owed',
  rejected: 'Not accepted', auto_accepted: 'Accepted automatically: no decision in time',
};

export const VOLUNTEER_STATUS: Record<string, string> = {
  submitted: 'Offer sent: waiting for a reply', accepted: 'Confirmed',
  rejected: 'Not taken up', no_response: 'No reply in time',
};

/** The status a person should see: paid work says paid, not "owed"; volunteering never mentions pay. */
export function statusLabel(c: Contribution): string {
  if (c.opportunity.kind === 'volunteer') return VOLUNTEER_STATUS[c.status] ?? c.status;
  return c.paid_at ? 'Paid' : STATUS[c.status];
}

/** Which contributor this browser is acting as. There are no accounts yet. */
@Injectable({ providedIn: 'root' })
export class Identity {
  readonly id = signal<number | null>(Identity.read());
  private static read(): number | null {
    try { const v = localStorage.getItem('contributorId'); return v ? Number(v) : null; } catch { return null; }
  }
  set(id: number | null) {
    this.id.set(id);
    try { id === null ? localStorage.removeItem('contributorId') : localStorage.setItem('contributorId', String(id)); } catch {}
  }
}

@Injectable({ providedIn: 'root' })
export class Api {
  private http = inject(HttpClient);
  csrf() {
    return this.http.get<{ bill_of_rights: string[]; volunteer_bill_of_rights: string[] }>('/api/csrf');
  }

  opportunities() { return this.http.get<{ opportunities: Opportunity[] }>('/api/opportunities'); }
  opportunity(id: number) { return this.http.get<Opportunity>(`/api/opportunities/${id}`); }

  me(id: number) { return this.http.get<Contributor>(`/api/contributors/${id}`); }
  join(name: string, contact: string) { return this.http.post<Contributor>('/api/contributors', { name, contact }); }
  optIn(contributor: number, agreement: number) { return this.http.post<Contributor>('/api/optins', { contributor, agreement }); }
  withdraw(optin: number) { return this.http.post<Contributor>(`/api/optins/${optin}/withdraw`, {}); }
  contribute(contributor: number, opportunity: number, work: string) {
    return this.http.post<Contributor>('/api/contributions', { contributor, opportunity, work });
  }

  brands() { return this.http.get<{ brands: { id: number; name: string }[] }>('/api/brands'); }
  brand(id: number) { return this.http.get<Brand>(`/api/brands/${id}`); }
  createBrand(b: object) { return this.http.post<Brand>('/api/brands', b); }
  editAgreement(id: number, a: object) { return this.http.put<Brand>(`/api/agreements/${id}`, a); }
  publish(id: number) { return this.http.post<Brand>(`/api/agreements/${id}/publish`, {}); }
  newVersion(brand: number) { return this.http.post<Brand>(`/api/brands/${brand}/agreements`, {}); }
  post(brand: number, o: object) { return this.http.post<Brand>(`/api/brands/${brand}/opportunities`, o); }
  close(id: number) { return this.http.post<Brand>(`/api/opportunities/${id}/close`, {}); }
  decide(id: number, decision: string, reason: string) {
    return this.http.post<Brand>(`/api/contributions/${id}/decide`, { decision, reason });
  }
  paid(id: number, reference: string) { return this.http.post<Brand>(`/api/contributions/${id}/paid`, { reference }); }
}
