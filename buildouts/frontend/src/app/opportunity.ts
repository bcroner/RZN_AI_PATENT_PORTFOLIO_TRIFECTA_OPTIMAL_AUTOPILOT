import { Component, computed, inject, signal } from '@angular/core';
import { CurrencyPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Api, Contributor, Identity, Opportunity, explain } from './api';

@Component({
  selector: 'app-opportunity',
  imports: [FormsModule, RouterLink, CurrencyPipe],
  template: `
    @if (o(); as o) {
      <a routerLink="/" class="back">← All opportunities</a>
      <h1>{{ o.title }}</h1>
      @if (o.kind === 'volunteer') {
        <p class="muted">{{ o.brand.name }}, a nonprofit · <b class="volunteer">Volunteer</b>
          @if (o.time_commitment) { · {{ o.time_commitment }} }</p>
      } @else {
        <p class="muted">{{ o.brand.name }} · <b class="pay">{{ o.pay_cents / 100 | currency }}</b> per accepted contribution</p>
      }
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }

      <section class="card">
        <h2>{{ o.kind === 'volunteer' ? 'How you can help' : 'The work' }}</h2>
        <p>{{ o.description }}</p>
        <h3>{{ o.kind === 'volunteer' ? 'What "done" looks like' : "How it's judged" }}</h3>
        <p>{{ o.acceptance_criteria }}</p>
        @if (o.requirements) {
          <h3>Before you start</h3>
          <p>{{ o.requirements }} <span class="muted">Anything this requires is provided free.</span></p>
        }
      </section>

      @if (o.agreement; as a) {
        <section class="card">
          <h2>{{ o.brand.name }}'s open agreement, version {{ a.version }}</h2>
          <pre class="agreement">{{ a.full_text }}</pre>
          <p class="muted mono">Fingerprint {{ a.content_hash.slice(0, 16) }}…
            This exact text is what you agree to, and it can't change under you.</p>
        </section>
      }

      <section class="card">
        @if (!identity.id()) {
          <h2>Before you start</h2>
          <p>Tell brands who you are and how to pay you. <a routerLink="/me">Set up your profile</a>, then come back.</p>
        } @else if (!optedIn()) {
          <h2>Opt in</h2>
          <p>Free and immediate. No one has to approve you. You can leave any time.</p>
          <button (click)="optIn()" [disabled]="busy()">I agree to version {{ o.agreement?.version }}: opt me in</button>
        } @else if (!o.is_open) {
          <p>This opportunity is closed.</p>
        } @else if (o.kind === 'volunteer') {
          <h2>Offer to help</h2>
          <p class="muted">{{ o.brand.name }} will confirm, or tell you why not, within
            {{ o.agreement?.review_days }} days. Offers are never confirmed automatically, so nobody
            ends up on a task without the training it needs.</p>
          <form class="stack" (ngSubmit)="submit()">
            <textarea [(ngModel)]="work" name="work" rows="4" placeholder="When you're available, and any relevant experience"></textarea>
            <button [disabled]="busy() || !work.trim()">Send offer</button>
          </form>
        } @else {
          <h2>Submit your contribution</h2>
          <p class="muted">The pay rate is locked when you submit. {{ o.brand.name }} must accept or reject
            it, with a reason, within {{ o.agreement?.review_days }} days, or it's accepted automatically.</p>
          <form class="stack" (ngSubmit)="submit()">
            <textarea [(ngModel)]="work" name="work" rows="6" placeholder="Your work, or a link to it"></textarea>
            <button [disabled]="busy() || !work.trim()">Submit</button>
          </form>
          @if (sent()) { <p class="ok-text">Submitted. Track it under <a routerLink="/me">My work</a>.</p> }
        }
      </section>
    } @else if (error()) { <p class="error">{{ error() }}</p> } @else { <p>Loading…</p> }
  `,
})
export class OpportunityPage {
  private api = inject(Api);
  identity = inject(Identity);
  private id = Number(inject(ActivatedRoute).snapshot.paramMap.get('id'));
  o = signal<Opportunity | null>(null);
  me = signal<Contributor | null>(null);
  error = signal('');
  busy = signal(false);
  sent = signal(false);
  work = '';

  optedIn = computed(() => {
    const a = this.o()?.agreement;
    return !!a && !!this.me()?.optins.some(x => x.agreement_id === a.id && !x.withdrawn_at);
  });

  constructor() {
    this.api.opportunity(this.id).subscribe({ next: o => this.o.set(o), error: e => this.error.set(explain(e)) });
    const me = this.identity.id();
    if (me) this.api.me(me).subscribe({ next: p => this.me.set(p), error: () => this.identity.set(null) });
  }

  private done = {
    next: (p: Contributor) => { this.me.set(p); this.busy.set(false); },
    error: (e: unknown) => { this.error.set(explain(e)); this.busy.set(false); },
  };

  optIn() {
    const a = this.o()?.agreement; const me = this.identity.id();
    if (!a || !me) return;
    this.busy.set(true); this.error.set('');
    this.api.optIn(me, a.id).subscribe(this.done);
  }

  submit() {
    const me = this.identity.id(); if (!me) return;
    this.busy.set(true); this.error.set('');
    this.api.contribute(me, this.id, this.work).subscribe({
      next: p => { this.done.next(p); this.work = ''; this.sent.set(true); },
      error: this.done.error,
    });
  }
}
