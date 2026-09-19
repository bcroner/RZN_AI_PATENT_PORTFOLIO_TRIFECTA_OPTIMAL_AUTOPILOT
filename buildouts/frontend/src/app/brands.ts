import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { Api, explain } from './api';

@Component({
  selector: 'app-brands',
  imports: [FormsModule, RouterLink],
  template: `
    <section class="card">
      <h1>Open your brand to contributors</h1>
      <p>Publish one open agreement and post paid work. Anyone can opt in and contribute
        without asking. In return, every agreement includes the Contributor Bill of Rights:
        free to join, no non-compete, no exclusivity, pay published up front, and a decision
        with a reason inside your review window, or the work is accepted automatically.</p>
      @if (error()) { <p class="error">{{ error() }}</p> }
      <form class="stack" (ngSubmit)="create()">
        <label>Brand name <input [(ngModel)]="b.name" name="n" /></label>
        <label>Mission, in a sentence or two <textarea [(ngModel)]="b.description" name="d" rows="2"></textarea></label>
        <label>How contributors reach you about payment <input [(ngModel)]="b.contact" name="c" /></label>
        <label>Your terms: what contributors may do with your brand, and what you receive
          <textarea [(ngModel)]="b.brand_terms" name="t" rows="4"
            placeholder="e.g. You may use the brand name and logo in work made for this program. On payment, the brand receives the right to publish the accepted work."></textarea></label>
        <label>Review window (days, 1–30) <input type="number" [(ngModel)]="b.review_days" name="r" /></label>
        <label class="check"><input type="checkbox" [(ngModel)]="b.nonprofit" name="np" />
          This is a nonprofit, and wants to welcome volunteers</label>
        @if (b.nonprofit) {
          <label>What makes it a nonprofit
            <input [(ngModel)]="b.nonprofit_basis" name="nb" placeholder="e.g. tax-exempt status, or fiscally sponsored by a registered charity" /></label>
          <label>Volunteer expenses policy: which expenses you reimburse, at what rate, or "none"
            <textarea [(ngModel)]="b.expenses_policy" name="ep" rows="2"></textarea></label>
          <p class="muted small">Only nonprofits may ask for volunteers. This can't be changed later, and
            volunteers are covered by the Volunteer Bill of Rights as well.</p>
        }
        <button [disabled]="!b.name || !b.contact || !b.brand_terms || (b.nonprofit && !b.nonprofit_basis)">Create brand (draft agreement)</button>
      </form>
    </section>

    @if (list().length) {
      <section class="card">
        <h2>Brand consoles</h2>
        <ul class="plain">@for (x of list(); track x.id) { <li><a [routerLink]="['/brands', x.id]">{{ x.name }}</a></li> }</ul>
      </section>
    }
  `,
})
export class Brands {
  private api = inject(Api);
  private router = inject(Router);
  list = signal<{ id: number; name: string }[]>([]);
  error = signal('');
  b = { name: '', description: '', contact: '', brand_terms: '', review_days: 7,
        nonprofit: false, nonprofit_basis: '', expenses_policy: '' };
  constructor() { this.api.brands().subscribe({ next: r => this.list.set(r.brands), error: e => this.error.set(explain(e)) }); }
  create() {
    this.api.createBrand(this.b).subscribe({
      next: x => this.router.navigate(['/brands', x.id]), error: e => this.error.set(explain(e)),
    });
  }
}
