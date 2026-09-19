import { Routes } from '@angular/router';
import { VentureList } from './venture-list';
import { VentureDetail } from './venture-detail';

export const routes: Routes = [
  { path: '', component: VentureList },
  { path: 'ventures/:id', component: VentureDetail },
  { path: '**', redirectTo: '' },
];
