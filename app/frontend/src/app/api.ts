import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export interface Step {
  key: string;
  title: string;
  done: boolean;
  available: boolean;
  next_action: string | null;
}
export interface Evidence { id: number; signal: string; source: string; kind: string; link: string; }
export interface Result {
  id: number; sample: number; metric: number; outcome: string; reason: string;
  override: string; override_reason: string; created_at: string;
}
export interface Probe {
  id: number; status: 'draft' | 'locked' | 'void'; locked_at: string | null; lock_hash: string;
  extension_used: boolean; assumption: string; expect_if_true: string; expect_if_false: string;
  primary_metric: string; min_sample: number; promote_at: number; kill_below: number;
  extension_allowed: boolean; duration_days: number; cost_ceiling_cents: number;
  results: Result[];
}
export interface Brief {
  id: number; one_sentence: string; who: string; pain_today: string;
  riskiest_assumption: string; admissible: boolean; evidence: Evidence[]; probes: Probe[];
}
export interface Conception { id: number; description: string; before_ai: boolean; ai_role: string; created_at: string; }
export interface Tier { id: number; customer_class: string; description: string; price_cents: number; published: boolean; }
export interface Venture {
  id: number; name: string; created_at: string; progress: Step[]; briefs: Brief[];
  conceptions: Conception[];
  charter: { thesis: string; non_negotiables: string; blast_radius: string } | null;
  tasks: { id: number; slug: string; title: string; candidates: number }[];
  tiers: Tier[];
  sales: { id: number; customer_class: string; price_cents: number }[];
  fairness_problems: string[];
}

/** Pull the server's explanation out of an error response. */
export function explain(e: unknown): string {
  if (e instanceof HttpErrorResponse) {
    return e.error?.error ?? `Request failed (${e.status}). Is the Django server running?`;
  }
  return String(e);
}

@Injectable({ providedIn: 'root' })
export class Api {
  private http = inject(HttpClient);

  csrf() { return this.http.get('/api/csrf'); }
  list() { return this.http.get<{ ventures: { id: number; name: string }[] }>('/api/ventures'); }
  create(name: string) { return this.http.post<Venture>('/api/ventures', { name }); }
  get(id: number) { return this.http.get<Venture>(`/api/ventures/${id}`); }

  addBrief(v: number, b: Partial<Brief>) { return this.http.post<Venture>(`/api/ventures/${v}/briefs`, b); }
  addEvidence(b: number, e: Partial<Evidence>) { return this.http.post<Venture>(`/api/briefs/${b}/evidence`, e); }
  addConception(v: number, c: Partial<Conception>) { return this.http.post<Venture>(`/api/ventures/${v}/conceptions`, c); }

  addProbe(b: number, p: object) { return this.http.post<Venture>(`/api/briefs/${b}/probes`, p); }
  lock(p: number) { return this.http.post<Venture>(`/api/probes/${p}/lock`, {}); }
  addResult(p: number, r: object) { return this.http.post<Venture>(`/api/probes/${p}/results`, r); }

  putCharter(v: number, c: object) { return this.http.put<Venture>(`/api/ventures/${v}/charter`, c); }
  addTask(v: number, t: object) { return this.http.post<Venture>(`/api/ventures/${v}/tasks`, t); }

  addTier(v: number, t: object) { return this.http.post<Venture>(`/api/ventures/${v}/tiers`, t); }
  publish(t: number) { return this.http.post<Venture>(`/api/tiers/${t}/publish`, {}); }
  addSale(v: number, s: object) { return this.http.post<Venture>(`/api/ventures/${v}/sales`, s); }
  floor(f: object): Observable<{ floor: number; explanation: string }> {
    return this.http.post<{ floor: number; explanation: string }>('/api/price-floor', f);
  }
}
