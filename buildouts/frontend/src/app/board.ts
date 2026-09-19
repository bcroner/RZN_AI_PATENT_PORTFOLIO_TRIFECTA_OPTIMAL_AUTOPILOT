import { Component, inject, signal } from '@angular/core';
import { CurrencyPipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { Api, Opportunity, explain } from './api';

@Component({
  selector: 'app-board',
  imports: [RouterLink, CurrencyPipe],
  template: `
    <section class="card intro">
      <h1>Paid work from established brands. No application. No permission.</h1>
      <p>Pick an opportunity, read the brand's open agreement, opt in, and contribute. Every
        agreement carries the same protections, which the brand can't remove:</p>
      <ul class="rights">
        @for (r of rights(); track r) { <li>{{ r }}</li> }
      </ul>
    </section>

    @if (error()) { <p class="error">{{ error() }}</p> }

    <section class="grid">
      @for (o of items(); track o.id) {
        <a class="card opp" [routerLink]="['/opportunities', o.id]">
          <span class="muted">{{ o.brand.name }}</span>
          <h2>{{ o.title }}</h2>
          <p>{{ o.description }}</p>
          <p class="pay">{{ o.pay_cents / 100 | currency }} per accepted contribution</p>
        </a>
      } @empty {
        <p class="muted">No open opportunities yet. Brands can post them under <a routerLink="/brands">For brands</a>.</p>
      }
    </section>
  `,
})
export class Board {
  private api = inject(Api);
  items = signal<Opportunity[]>([]);
  rights = signal<string[]>([]);
  error = signal('');
  constructor() {
    this.api.opportunities().subscribe({ next: r => this.items.set(r.opportunities), error: e => this.error.set(explain(e)) });
    this.api.csrf().subscribe(r => this.rights.set(r.bill_of_rights));
  }
}
