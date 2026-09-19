import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Api } from './api';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <header class="top">
      <a routerLink="/" class="brand">Open Buildouts</a>
      <nav>
        <a routerLink="/" routerLinkActive="on" [routerLinkActiveOptions]="{ exact: true }">Opportunities</a>
        <a routerLink="/me" routerLinkActive="on">My work</a>
        <a routerLink="/brands" routerLinkActive="on">For brands</a>
      </nav>
    </header>
    <main><router-outlet /></main>
  `,
})
export class App {
  constructor() { inject(Api).csrf().subscribe(); }
}
