import { AppShell } from '../app/AppShell';
import { useToast } from '../components/common/Toast';
import { PreviewProvider } from './PreviewContext';

export function PreviewApp({ banner: _banner }: { banner: string }) {
  const { toast, Toast } = useToast();

  return (
    <PreviewProvider toast={toast}>
      <AppShell />
      {Toast}
    </PreviewProvider>
  );
}