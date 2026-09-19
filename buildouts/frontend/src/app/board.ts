import { Component, computed, inject, signal } from '@angular/core';
import { CurrencyPipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { Api, Opportunity, explain } from './api';

@Component({
  selector: 'app-board',
  imports: [RouterLink, CurrencyPipe],
  template: `
    <section class="card intro">
      <h1>Paid work from established brands, and volunteering for nonprofits. No application. No permission.</h1>
      <p>Pick an opportunity, read the organization's open agreement, opt in, and contribute. Every
        agreement carries protections the organization can't remove.</p>
      <details><summary>Contributor Bill of Rights: for paid work</summary>
        <ul class="rights">@for (r of rights(); track r) { <li>{{ r }}</li> }</ul></details>
      <details><summary>Volunteer Bill of Rights: for nonprofits</summary>
        <ul class="rights">@for (r of volunteerRights(); track r) { <li>{{ r }}</li> }</ul></details>
    </section>

    @if (error()) { <p class="error">{{ error() }}</p> }

    <div class="row filter" role="group" aria-label="Show">
      <button [class.on]="show() === 'all'" (click)="show.set('all')">All</button>
      <button [class.on]="show() === 'paid'" (click)="show.set('paid')">Paid work</button>
      <button [class.on]="show() === 'volunteer'" (click)="show.set('volunteer')">Volunteer</button>
    </div>

    <section class="grid">
      @for (o of visible(); track o.id) {
        <a class="card opp" [routerLink]="['/opportunities', o.id]">
          <span class="muted">{{ o.brand.name }} @if (o.brand.nonprofit) { · nonprofit }</span>
          <h2>{{ o.title }}</h2>
          <p>{{ o.description }}</p>
          @if (o.kind === 'volunteer') {
            <p class="volunteer">Volunteer @if (o.time_commitment) { · {{ o.time_commitment }} }</p>
          } @else {
            <p class="pay">{{ o.pay_cents / 100 | currency }} per accepted contribution</p>
          }
        </a>
      } @empty {
        <p class="muted">Nothing here yet. Organizations can post under <a routerLink="/brands">For brands</a>.</p>
      }
    </section>
  `,
})
export class Board {
  private api = inject(Api);
  items = signal<Opportunity[]>([]);
  rights = signal<string[]>([]);
  volunteerRights = signal<string[]>([]);
  error = signal('');
  show = signal<'all' | 'paid' | 'volunteer'>('all');
  visible = computed(() => this.show() === 'all' ? this.items() : this.items().filter(o => o.kind === this.show()));
  constructor() {
    this.api.opportunities().subscribe({ next: r => this.items.set(r.opportunities), error: e => this.error.set(explain(e)) });
    this.api.csrf().subscribe(r => { this.rights.set(r.bill_of_rights); this.volunteerRights.set(r.volunteer_bill_of_rights); });
  }
}
