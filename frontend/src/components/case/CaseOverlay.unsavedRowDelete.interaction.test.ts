import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const overlaySource = readFileSync(resolve(__dirname, 'CaseOverlay.tsx'), 'utf8');
const scenarioSource = readFileSync(resolve(__dirname, 'ScenarioFlyout.tsx'), 'utf8');

describe('Live unsaved resource row delete notifications', () => {
  it('does not toast when removing unsaved rows in Live Mode', () => {
    expect(overlaySource).not.toContain('Unsaved row removed');
    expect(overlaySource).not.toContain("toast(mode === 'live' ? 'Unsaved row removed'");
    expect(overlaySource).toMatch(/markResourceWork\(work\);\s*\n\s*if \(mode !== 'live'\)/);
  });

  it('keeps persisted-row delete confirmation and Resource removed toast in Live', () => {
    expect(overlaySource).toContain("'Resource removed'");
    expect(overlaySource).toContain('deleteResourceRow');
  });

  it('keeps Preview-only undo toast for unsaved row removal', () => {
    expect(overlaySource).toContain("toast('Row removed'");
    expect(overlaySource).toContain('Row restored (Preview Only)');
  });

  it('What-If staging deletes rows without row-removed toast', () => {
    expect(scenarioSource).not.toContain('Unsaved row removed');
    expect(scenarioSource).not.toContain("toast('Row removed'");
    expect(scenarioSource).toMatch(/onDel=\{[\s\S]*touchStagingResources/);
  });
});