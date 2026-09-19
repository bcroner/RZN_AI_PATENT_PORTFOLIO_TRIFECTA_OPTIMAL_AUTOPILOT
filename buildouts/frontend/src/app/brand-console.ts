import { Component, computed, inject, signal } from '@angular/core';
import { CurrencyPipe, DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Observable } from 'rxjs';
import { Api, Brand, explain, statusLabel } from './api';

@Component({
  selector: 'app-brand-console',
  imports: [FormsModule, RouterLink, CurrencyPipe, DatePipe],
  template: `
    @if (b(); as b) {
      <a routerLink="/brands" class="back">← Brands</a>
      <h1>{{ b.name }}</h1>
      @if (b.description) { <p class="muted">{{ b.description }}</p> }
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }

      <section class="totals">
        <div class="card"><span class="muted">You owe contributors</span><b>{{ b.owed_cents / 100 | currency }}</b></div>
        <div class="card"><span class="muted">Paid out</span><b>{{ b.paid_cents / 100 | currency }}</b></div>
      </section>

      <!-- Agreement -->
      <section class="card">
        <h2>Open agreement</h2>
        @if (draft(); as d) {
          <p class="muted">Version {{ d.version }}: draft. Nobody can opt in until you publish.
            After publishing it can't be edited, only replaced by a new version.</p>
          <form class="stack" (ngSubmit)="saveDraft(d.id)">
            <label>Your terms <textarea [(ngModel)]="terms" name="t" rows="4"></textarea></label>
            <label>Review window (days) <input type="number" [(ngModel)]="days" name="d" /></label>
            @if (b.nonprofit) {
              <label>Volunteer expenses policy <textarea [(ngModel)]="expenses" name="ep" rows="2"></textarea></label>
            }
            <div class="row"><button [disabled]="busy()">Save draft</button>
              <button type="button" (click)="publish(d.id)" [disabled]="busy()">Publish version {{ d.version }}</button></div>
          </form>
        }
        @if (current(); as a) {
          <p>Live: <b>version {{ a.version }}</b>, published {{ a.published_at | date }}
            @if (!a.intact) { <span class="badge rejected">text altered: opt-ins blocked</span> }</p>
          <details><summary>Read the full text</summary><pre class="agreement">{{ a.full_text }}</pre></details>
          @if (!draft()) { <button class="link" (click)="newVersion()">Start a new version</button> }
        }
      </section>

      <!-- Opportunities -->
      <section class="card">
        <h2>Opportunities</h2>
        @for (o of b.opportunities; track o.id) {
          <div class="row-item"><b>{{ o.title }}</b> ·
            {{ o.kind === 'volunteer' ? 'Volunteer' : (o.pay_cents / 100 | currency) }}
            @if (o.is_open) { <button class="link" (click)="close(o.id)">Close</button> }
            @else { <span class="badge">closed</span> }</div>
        }
        @if (current()) {
          <form class="stack" (ngSubmit)="post()">
            @if (b.nonprofit) {
              <fieldset class="row"><legend>Type</legend>
                <label><input type="radio" name="kind" value="paid" [(ngModel)]="opp.kind" /> Paid</label>
                <label><input type="radio" name="kind" value="volunteer" [(ngModel)]="opp.kind" /> Volunteer</label>
              </fieldset>
            }
            <input [(ngModel)]="opp.title" name="ot" placeholder="Title" />
            <textarea [(ngModel)]="opp.description" name="od" rows="2" placeholder="What's needed"></textarea>
            <textarea [(ngModel)]="opp.acceptance_criteria" name="oa" rows="2" placeholder="What 'done' looks like: stated before anyone starts"></textarea>
            <input [(ngModel)]="opp.requirements" name="orq" placeholder="Training, checks, or gear needed first (you provide it free)" />
            <input [(ngModel)]="opp.time_commitment" name="otc" placeholder="Time commitment, e.g. 3 hours" />
            @if (opp.kind === 'paid') {
              <label>Pay per accepted contribution ($) <input type="number" [(ngModel)]="opp.pay" name="op" /></label>
            } @else {
              <p class="muted small">Volunteer roles are unpaid. If this work would otherwise be someone's
                paycheck, post it as paid instead.</p>
            }
            <button [disabled]="busy()">Post opportunity</button>
          </form>
        } @else { <p class="muted">Publish your agreement to post paid work.</p> }
      </section>

      <!-- Review and pay -->
      <section class="card">
        <h2>Contributions</h2>
        @for (c of b.contributions; track c.id) {
          <div class="row-item">
            <div><b>{{ c.opportunity.title }}</b> by {{ c.contributor.name }} ·
              {{ c.opportunity.kind === 'volunteer' ? 'Volunteer' : (c.pay_cents / 100 | currency) }}
              <span class="badge {{ c.paid_at ? 'accepted' : c.status }}">{{ label(c) }}</span></div>
            <pre class="work">{{ c.work }}</pre>
            @if (c.status === 'submitted' && c.opportunity.kind === 'volunteer') {
              <p class="muted">Reply by {{ c.deadline | date: 'medium' }}. Unanswered offers are shown to the volunteer as "no reply".</p>
              <div class="row">
                <button (click)="decide(c.id, 'accept')" [disabled]="busy()">Confirm</button>
                <input [(ngModel)]="reasons[c.id]" name="r{{ c.id }}" placeholder="Reason, required to decline" />
                <button (click)="decide(c.id, 'reject')" [disabled]="busy()">Decline</button>
              </div>
            } @else if (c.status === 'submitted') {
              <p class="muted">Decide by {{ c.deadline | date: 'medium' }}, or it's accepted automatically.</p>
              <div class="row">
                <button (click)="decide(c.id, 'accept')" [disabled]="busy()">Accept</button>
                <input [(ngModel)]="reasons[c.id]" name="r{{ c.id }}" placeholder="Reason, required to reject" />
                <button (click)="decide(c.id, 'reject')" [disabled]="busy()">Reject</button>
              </div>
            } @else if (c.opportunity.kind === 'paid' && (c.status === 'accepted' || c.status === 'auto_accepted') && !c.paid_at) {
              <div class="row">
                <span>Pay {{ c.contributor.name }} via {{ c.contributor.contact }}, then:</span>
                <input [(ngModel)]="refs[c.id]" name="p{{ c.id }}" placeholder="Payment reference" />
                <button (click)="paid(c.id)" [disabled]="busy()">Mark paid</button>
              </div>
            } @else if (c.paid_at) { <p class="muted">Paid {{ c.paid_at | date }} · {{ c.payment_reference }}</p> }
            @if (c.reason) { <div class="reason">“{{ c.reason }}”</div> }
          </div>
        } @empty { <p class="muted">No contributions yet.</p> }
      </section>
    } @else if (error()) { <p class="error">{{ error() }}</p> } @else { <p>Loading…</p> }
  `,
})
export class BrandConsole {
  private api = inject(Api);
  private id = Number(inject(ActivatedRoute).snapshot.paramMap.get('id'));
  b = signal<Brand | null>(null);
  error = signal('');
  busy = signal(false);
  label = statusLabel;
  terms = ''; days = 7; expenses = '';
  opp = this.blankOpp();
  private blankOpp() {
    return { kind: 'paid' as 'paid' | 'volunteer', title: '', description: '', acceptance_criteria: '',
             requirements: '', time_commitment: '', pay: null as number | null };
  }
  reasons: Record<number, string> = {};
  refs: Record<number, string> = {};

  draft = computed(() => this.b()?.agreements.find(a => !a.published) ?? null);
  current = computed(() => [...(this.b()?.agreements ?? [])].reverse().find(a => a.published) ?? null);

  constructor() { this.run(this.api.brand(this.id)); }

  private run(obs: Observable<Brand>, after?: () => void) {
    this.busy.set(true); this.error.set('');
    obs.subscribe({
      next: b => {
        this.b.set(b);
        const d = b.agreements.find(a => !a.published);
        if (d) { this.terms = d.brand_terms; this.days = d.review_days; this.expenses = d.expenses_policy; }
        after?.(); this.busy.set(false);
      },
      error: e => { this.error.set(explain(e)); this.busy.set(false); },
    });
  }

  private draftFields() {
    return { brand_terms: this.terms, review_days: this.days, expenses_policy: this.expenses };
  }
  saveDraft(id: number) { this.run(this.api.editAgreement(id, this.draftFields())); }
  publish(id: number) {
    // Save first so what's published is exactly what's on screen.
    this.run(this.api.editAgreement(id, this.draftFields()), () => this.run(this.api.publish(id)));
  }
  newVersion() { this.run(this.api.newVersion(this.id)); }
  post() {
    const { pay, ...rest } = this.opp;
    const pay_cents = rest.kind === 'volunteer' ? 0 : Math.round((pay ?? 0) * 100);
    this.run(this.api.post(this.id, { ...rest, pay_cents }), () => (this.opp = this.blankOpp()));
  }
  close(id: number) { this.run(this.api.close(id)); }
  decide(id: number, d: string) { this.run(this.api.decide(id, d, this.reasons[id] ?? '')); }
  paid(id: number) { this.run(this.api.paid(id, this.refs[id] ?? '')); }
}
