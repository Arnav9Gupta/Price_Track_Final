import '@testing-library/jest-dom/vitest';

if (typeof HTMLDialogElement !== 'undefined') {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    if (!this.open) {
      this.setAttribute('open', '');
      Object.defineProperty(this, 'open', { configurable: true, value: true });
    }
    if (!this.hasAttribute('open')) this.setAttribute('open', '');
  };
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    if (this.open) {
      this.removeAttribute('open');
      Object.defineProperty(this, 'open', { configurable: true, value: false });
    }
  };
}