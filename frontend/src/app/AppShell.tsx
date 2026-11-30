import { useEffect, type ReactNode } from 'react';
import { Header } from '../components/layout/Header';
import { Rail } from '../components/layout/Rail';
import { ProfileMenu } from '../components/layout/ProfileMenu';
import { PricingCasesPage } from '../components/dashboard/PricingCasesPage';
import { AdministrationPage } from '../components/admin/AdministrationPage';
import { CaseOverlay } from '../components/case/CaseOverlay';
import { ClientRateCardModal } from '../components/case/ClientRateCardModal';
import { ConfirmDialog } from '../components/common/ConfirmDialog';
import { useAppData } from '../context/AppDataContext';

export function AppShell({ children }: { children?: ReactNode }) {
  const { mode, livePersonaEpoch } = useAppData();
  const live = mode === 'live';

  useEffect(() => {
    if (!live) return;
    document.body.classList.add('pt-live-app');
    return () => document.body.classList.remove('pt-live-app');
  }, [live]);

  return (
    <>
      <Header />
      <div id="wrap" className={live ? 'pt-live-shell' : undefined}>
        {!live ? <Rail /> : null}
        <main id="main" className={live ? 'pt-live-main' : undefined} key={live ? `live-${livePersonaEpoch ?? 0}` : 'preview'}>
          {children ?? <AppMain />}
        </main>
      </div>
      <ProfileMenu />
      <CaseOverlay key={live ? `case-ov-${livePersonaEpoch ?? 0}` : 'preview-ov'} />
      <ClientRateCardModal />
      <AppDialog />
    </>
  );
}

function AppDialog() {
  const { ui, resolveDialog } = useAppData();
  if (!ui.dialog) return null;
  return (
    <ConfirmDialog
      open
      title={ui.dialog.title}
      message={ui.dialog.message}
      buttons={ui.dialog.buttons}
      onResolve={resolveDialog}
      onClose={() => resolveDialog(ui.dialog!.buttons[0]?.value ?? 'n')}
    />
  );
}

function AppMain() {
  const { ui } = useAppData();
  if (ui.page === 'admin') return <AdministrationPage />;
  return <PricingCasesPage />;
}