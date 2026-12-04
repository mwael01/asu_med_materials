import {
  getUserStoredYear,
  hasSeenDeveloperWelcome,
  markDeveloperWelcomeSeen,
} from '../../utils/storage';

const EXCLUDED_PATH_PATTERN = /^\/(admin|profile)(\/|$)/;

export function isExcludedDeveloperWelcomePath(pathname: string): boolean {
  return EXCLUDED_PATH_PATTERN.test(pathname);
}

export function isHomeAutoRedirectActive(): boolean {
  if (location.pathname !== '/') return false;
  const root = document.querySelector<HTMLElement>('[data-home-year-redirect]');
  if (!root) return false;
  const params = new URLSearchParams(location.search);
  if (root.dataset.autoRedirect === 'false' || params.get('redirect') === 'false') return false;
  return getUserStoredYear() !== null;
}

export function shouldDeferForYearSelector(
  yearDialog: HTMLDialogElement | null,
  pathname: string
): boolean {
  if (!yearDialog) return false;
  if (yearDialog.open) return true;
  return !getUserStoredYear() && !isExcludedDeveloperWelcomePath(pathname);
}

export function initDeveloperWelcome(): void {
  const dialog = document.querySelector<HTMLDialogElement>('#developer-welcome');
  if (!dialog || dialog.dataset.initialized) return;
  dialog.dataset.initialized = 'true';

  const closeDialog = () => {
    if (dialog.open) dialog.close();
  };

  dialog.addEventListener('close', () => {
    markDeveloperWelcomeSeen();
  });

  dialog
    .querySelectorAll<HTMLButtonElement>('[data-close-developer-welcome]')
    .forEach((button) => {
      button.addEventListener('click', closeDialog);
    });

  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) {
      closeDialog();
    }
  });

  const pathname = location.pathname;
  if (
    hasSeenDeveloperWelcome() ||
    isExcludedDeveloperWelcomePath(pathname) ||
    isHomeAutoRedirectActive()
  ) {
    return;
  }

  const openWelcome = () => {
    if (hasSeenDeveloperWelcome() || dialog.open || dialog.isConnected === false) return;
    dialog.showModal();
    const primaryClose = dialog.querySelector<HTMLElement>('[data-developer-welcome-primary]');
    primaryClose?.focus();
  };

  const yearDialog = document.querySelector<HTMLDialogElement>('#year-selector');
  if (shouldDeferForYearSelector(yearDialog, pathname)) {
    yearDialog!.addEventListener(
      'close',
      () => {
        // When a year is chosen, yearSelector navigates to the destination page;
        // astro:after-swap opens the welcome modal cleanly once navigation completes.
        if (getUserStoredYear()) return;
        openWelcome();
      },
      { once: true }
    );
    return;
  }

  openWelcome();
}
