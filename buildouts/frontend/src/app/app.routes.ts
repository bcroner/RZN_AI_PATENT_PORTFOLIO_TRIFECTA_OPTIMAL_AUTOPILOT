import { Routes } from '@angular/router';
import { Board } from './board';
import { OpportunityPage } from './opportunity';
import { MyWork } from './my-work';
import { Brands } from './brands';
import { BrandConsole } from './brand-console';

export const routes: Routes = [
  { path: '', component: Board },
  { path: 'opportunities/:id', component: OpportunityPage },
  { path: 'me', component: MyWork },
  { path: 'brands', component: Brands },
  { path: 'brands/:id', component: BrandConsole },
  { path: '**', redirectTo: '' },
];
