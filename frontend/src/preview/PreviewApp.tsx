import { Header } from '../components/layout/Header';
import { Rail } from '../components/layout/Rail';
import { ProfileMenu } from '../components/layout/ProfileMenu';
import { PricingCasesPage } from '../components/dashboard/PricingCasesPage';
import { AdministrationPage } from '../components/admin/AdministrationPage';
import { CaseOverlay } from '../components/case/CaseOverlay';
import { ClientRateCardModal } from '../components/case/ClientRateCardModal';
import { useToast } from '../components/common/Toast';
import { ConfirmDialog } from '../components/common/ConfirmDialog';
import { PreviewProvider, usePreview } from './PreviewContext';

export function PreviewApp({ banner: _banner }: { banner: string }) {
  const { toast, Toast } = useToast();

  return (
    <PreviewProvider toast={toast}>
      <Header />
      <div id="wrap">
        <Rail />
        <main id="main">
          <PreviewMain />
        </main>
      </div>
      <ProfileMenu />
      <CaseOverlay />
      <ClientRateCardModal />
      <PreviewDialog />
      {Toast}
    </PreviewProvider>
  );
}

function PreviewDialog() {
  const { ui, resolveDialog } = usePreview();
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

function PreviewMain() {
  const { ui } = usePreview();
  if (ui.page === 'admin') return <AdministrationPage />;
  return <PricingCasesPage />;
}