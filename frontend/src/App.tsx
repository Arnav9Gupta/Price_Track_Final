import { isLiveMode, isPreviewMode, previewActive } from './config/mode';
import { LiveApp } from './live/LiveApp';
import { PreviewApp } from './preview/PreviewApp';

export function App() {
  if (previewActive) {
    return <PreviewApp banner="Frontend Preview Mode · synthetic data only · no SQL Server · no backend authentication" />;
  }
  if (isLiveMode) {
    return <LiveApp />;
  }
  return (
    <div className="note e" style={{ margin: 24, maxWidth: 520 }}>
      Price Track React frontend is not configured for this build mode ({import.meta.env.MODE}). Use{' '}
      <code>npm run dev</code> for Preview Mode or <code>npm run dev:live</code> for live FastAPI integration.
      {isPreviewMode && import.meta.env.PROD ? ' Preview Mode cannot run in production builds.' : null}
    </div>
  );
}