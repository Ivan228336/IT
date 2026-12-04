import {
  ApplicationConfig,
  provideBrowserGlobalErrorListeners,
} from '@angular/core';
import { provideRouter, withViewTransitions } from '@angular/router';

import { routes } from './app.routes';
import {
  provideTablerIcons,
  IconBrandAngular,
  IconHome,
  IconSearch,
  IconUser,
} from '@tabler/icons-angular';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideRouter(routes, withViewTransitions()),
    provideTablerIcons({ IconBrandAngular, IconHome, IconSearch, IconUser }),
  ],
};
