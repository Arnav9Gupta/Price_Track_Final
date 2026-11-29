import type { ReactNode } from 'react';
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
  return (
    <>
      <Header />
      <div id="wrap">
        <Rail />
        <main id="main">{children ?? <AppMain />}</main>
      </div>
      <ProfileMenu />
      <CaseOverlay />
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