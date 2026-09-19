import { Component, computed, inject, signal } from '@angular/core';
import { CurrencyPipe, DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Observable } from 'rxjs';
import { Api, Probe, Step, Venture, explain } from './api';

@Component({
  selector: 'app-venture-detail',
  imports: [FormsModule, RouterLink, DatePipe, CurrencyPipe],
  templateUrl: './venture-detail.html',
})
export class VentureDetail {
  private api = inject(Api);
  private id = Number(inject(ActivatedRoute).snapshot.paramMap.get('id'));

  v = signal<Venture | null>(null);
  error = signal('');
  busy = signal(false);

  steps = computed(() => {
    const map: Record<string, Step> = {};
    for (const s of this.v()?.progress ?? []) map[s.key] = s;
    return map;
  });
  lockedProbes = computed(() =>
    (this.v()?.briefs ?? []).flatMap(b => b.probes).filter(p => p.status !== 'draft'));
  admissibleBriefs = computed(() => (this.v()?.briefs ?? []).filter(b => b.admissible));

  // Form models.
  brief = { one_sentence: '', who: '', pain_today: '', riskiest_assumption: '' };
  evidence: Record<number, { signal: string; source: string; kind: string; link: string }> = {};
  conception = { description: '', before_ai: null as boolean | null, ai_role: '' };
  probe: Record<number, any> = {};
  result: Record<number, { sample: number | null; metric: number | null; override: string; override_reason: string }> = {};
  charter = { thesis: '', non_negotiables: '', blast_radius: '' };
  task = { title: '', spec: '', acceptance: '', candidates: 3 };
  tier = { customer_class: '', description: '', price: null as number | null };
  sale = { customer_class: '', price: null as number | null };
  floorIn = { hours: 10, hourly_rate: 100, direct_costs: 0 };
  floorOut = signal('');

  constructor() {
    this.api.get(this.id).subscribe({ next: v => this.load(v), error: e => this.error.set(explain(e)) });
  }

  private load(v: Venture) {
    this.v.set(v);
    if (v.charter) this.charter = { ...v.charter };
  }

  /** Run a write, refresh from the server's answer, and surface its explanation on failure. */
  private run(obs: Observable<Venture>, reset?: () => void) {
    this.busy.set(true);
    this.error.set('');
    obs.subscribe({
      next: v => { this.load(v); reset?.(); this.busy.set(false); },
      error: e => { this.error.set(explain(e)); this.busy.set(false); },
    });
  }

  ev(bid: number) {
    return (this.evidence[bid] ??= { signal: '', source: '', kind: 'revealed', link: '' });
  }
  pr(bid: number) {
    return (this.probe[bid] ??= {
      assumption: '', expect_if_true: '', expect_if_false: '', primary_metric: '',
      min_sample: 8, promote_at: 2, kill_below: 1, extension_allowed: true,
      duration_days: 28, cost_ceiling: 0,
    });
  }
  rs(pid: number) {
    return (this.result[pid] ??= { sample: null, metric: null, override: '', override_reason: '' });
  }

  addBrief() {
    this.run(this.api.addBrief(this.id, this.brief),
      () => (this.brief = { one_sentence: '', who: '', pain_today: '', riskiest_assumption: '' }));
  }
  addEvidence(bid: number) {
    this.run(this.api.addEvidence(bid, this.ev(bid)), () => delete this.evidence[bid]);
  }
  addConception() {
    if (this.conception.before_ai === null) {
      this.error.set('Answer honestly: did you have this idea before any AI suggested it?');
      return;
    }
    this.run(this.api.addConception(this.id, this.conception as any),
      () => (this.conception = { description: '', before_ai: null, ai_role: '' }));
  }
  addProbe(bid: number) {
    const p = this.pr(bid);
    const { cost_ceiling, ...rest } = p;
    this.run(this.api.addProbe(bid, { ...rest, cost_ceiling_cents: Math.round((cost_ceiling || 0) * 100) }),
      () => delete this.probe[bid]);
  }
  lock(p: Probe) {
    const ok = confirm('Lock these rules? After locking they can never be changed. ' +
      'Changing them would void the probe. Do this before collecting any data.');
    if (ok) this.run(this.api.lock(p.id));
  }
  addResult(pid: number) {
    const r = this.rs(pid);
    const payload: any = { sample: r.sample, metric: r.metric };
    if (r.override) { payload.override = r.override; payload.override_reason = r.override_reason; }
    this.run(this.api.addResult(pid, payload), () => delete this.result[pid]);
  }
  saveCharter() { this.run(this.api.putCharter(this.id, this.charter)); }
  addTask() {
    this.run(this.api.addTask(this.id, this.task),
      () => (this.task = { title: '', spec: '', acceptance: '', candidates: 3 }));
  }
  addTier() {
    this.run(this.api.addTier(this.id, {
      customer_class: this.tier.customer_class, description: this.tier.description,
      price_cents: Math.round((this.tier.price ?? 0) * 100),
    }), () => (this.tier = { customer_class: '', description: '', price: null }));
  }
  publish(tid: number) { this.run(this.api.publish(tid)); }
  addSale() {
    this.run(this.api.addSale(this.id, {
      customer_class: this.sale.customer_class, price_cents: Math.round((this.sale.price ?? 0) * 100),
    }), () => (this.sale = { customer_class: '', price: null }));
  }
  calcFloor() {
    this.api.floor(this.floorIn).subscribe({
      next: r => this.floorOut.set(`$${r.floor.toFixed(2)} (${r.explanation})`),
      error: e => this.error.set(explain(e)),
    });
  }

  outcomeLabel(o: string) {
    return ({ promote: 'PROMOTE: build it', kill: 'KILL: stop here', extend: 'EXTEND: one more round',
      insufficient: 'Too little data' } as Record<string, string>)[o] ?? o;
  }
}
