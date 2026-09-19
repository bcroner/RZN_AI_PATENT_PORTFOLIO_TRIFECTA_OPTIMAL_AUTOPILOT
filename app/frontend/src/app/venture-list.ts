import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { Api, explain } from './api';

@Component({
  selector: 'app-venture-list',
  imports: [FormsModule, RouterLink],
  template: `
    <section class="card intro">
      <h1>Start a venture</h1>
      <p>Six steps, in order. You can't skip ahead: each one protects you from the
        expensive mistakes, like building something nobody wanted.</p>
      <ol class="path">
        <li><b>Observe</b> a real problem people already pay to work around</li>
        <li><b>Record</b> what you conceived, in your own words</li>
        <li><b>Test</b> it, with pass/fail lines locked before any data</li>
        <li><b>Let the evidence decide</b> whether to build</li>
        <li><b>Build</b> it with the overnight harness</li>
        <li><b>Price it fairly</b>: one published price for everyone in a class</li>
      </ol>
      <form (ngSubmit)="create()" class="row">
        <input [(ngModel)]="name" name="name" placeholder="Name your venture" required />
        <button type="submit" [disabled]="!name.trim()">Start</button>
      </form>
      @if (error()) { <p class="error">{{ error() }}</p> }
    </section>

    @if (ventures().length) {
      <section class="card">
        <h2>Your ventures</h2>
        <ul class="plain">
          @for (v of ventures(); track v.id) {
            <li><a [routerLink]="['/ventures', v.id]">{{ v.name }}</a></li>
          }
        </ul>
      </section>
    }
  `,
})
export class VentureList {
  private api = inject(Api);
  private router = inject(Router);
  ventures = signal<{ id: number; name: string }[]>([]);
  error = signal('');
  name = '';

  constructor() {
    this.api.list().subscribe({
      next: r => this.ventures.set(r.ventures),
      error: e => this.error.set(explain(e)),
    });
  }

  create() {
    this.api.create(this.name.trim()).subscribe({
      next: v => this.router.navigate(['/ventures', v.id]),
      error: e => this.error.set(explain(e)),
    });
  }
}
