import { Component, inject, signal } from '@angular/core';
import { CurrencyPipe, DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Api, Contributor, Identity, explain, statusLabel } from './api';

@Component({
  selector: 'app-my-work',
  imports: [FormsModule, RouterLink, CurrencyPipe, DatePipe],
  template: `
    @if (error()) { <p class="error" role="alert">{{ error() }}</p> }

    @if (me(); as me) {
      <h1>{{ me.name }}</h1>
      <p class="muted">Brands pay you via: {{ me.contact }} ·
        <button class="link" (click)="signOut()">Not you?</button></p>

      <section class="totals">
        <div class="card"><span class="muted">Owed to you</span><b>{{ me.owed_cents / 100 | currency }}</b></div>
        <div class="card"><span class="muted">Paid</span><b>{{ me.paid_cents / 100 | currency }}</b></div>
      </section>

      <section class="card">
        <h2>Your contributions</h2>
        @for (c of me.contributions; track c.id) {
          <div class="row-item">
            <div><b>{{ c.opportunity.title }}</b> · {{ c.opportunity.brand }}
              <span class="badge {{ c.paid_at ? 'accepted' : c.status }}">{{ label(c) }}</span></div>
            <div class="muted">{{ c.opportunity.kind === 'volunteer' ? 'Volunteer' : (c.pay_cents / 100 | currency) }} ·
              {{ c.opportunity.kind === 'volunteer' ? 'offered' : 'submitted' }} {{ c.submitted_at | date: 'medium' }}
              @if (c.status === 'submitted') { · reply due by {{ c.deadline | date: 'medium' }} }
              @if (c.paid_at) { · paid {{ c.paid_at | date }} ({{ c.payment_reference }}) }</div>
            @if (c.reason) { <div class="reason">“{{ c.reason }}”</div> }
          </div>
        } @empty { <p class="muted">Nothing yet. <a routerLink="/">Find an opportunity.</a></p> }
      </section>

      <section class="card">
        <h2>Agreements you've opted into</h2>
        @for (o of me.optins; track o.id) {
          <div class="row-item">
            {{ o.brand }}, version {{ o.version }} · since {{ o.accepted_at | date }}
            @if (o.withdrawn_at) { <span class="badge">withdrawn</span> }
            @else { <button class="link" (click)="withdraw(o.id)">Stop contributing</button> }
          </div>
        } @empty { <p class="muted">None yet.</p> }
        <p class="muted">Stopping is free and immediate. Anything already accepted is still owed to you.</p>
      </section>
    } @else if (!identity.id()) {
      <section class="card">
        <h1>Set up your profile</h1>
        <p>No application and no approval. Just who you are and how brands should pay you.</p>
        <form class="stack" (ngSubmit)="join()">
          <input [(ngModel)]="name" name="name" placeholder="Your name" />
          <input [(ngModel)]="contact" name="contact" placeholder="How to pay you (e.g. email for payment)" />
          <button [disabled]="!name.trim() || !contact.trim()">Create profile</button>
        </form>
        <p class="muted small">This is independent contract work, not employment. You're paid per accepted
          contribution, not a set wage, and you're responsible for your own taxes.</p>
      </section>
    } @else { <p>Loading…</p> }
  `,
})
export class MyWork {
  private api = inject(Api);
  identity = inject(Identity);
  me = signal<Contributor | null>(null);
  error = signal('');
  label = statusLabel;
  name = ''; contact = '';

  constructor() {
    const id = this.identity.id();
    if (id) this.api.me(id).subscribe({ next: p => this.me.set(p), error: () => this.identity.set(null) });
  }

  join() {
    this.api.join(this.name.trim(), this.contact.trim()).subscribe({
      next: p => { this.identity.set(p.id); this.me.set(p); },
      error: e => this.error.set(explain(e)),
    });
  }
  withdraw(id: number) {
    this.api.withdraw(id).subscribe({ next: p => this.me.set(p), error: e => this.error.set(explain(e)) });
  }
  signOut() { this.identity.set(null); this.me.set(null); }
}
