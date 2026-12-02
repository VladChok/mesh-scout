/* Keep the installed Mesh Scout worker and its recovery-cohort pins intact. */
importScripts('background.js', 'tripo-intake-core.js', 'tripo-intake-worker.js');

installTripoIntake({
  chrome,
  request: DirectBridge.request,
  formatReceipt: DirectBridge.formatReceipt,
  ready: () => restored,
  gate: perform => P031Recovery.gate('native', perform),
  assertIdle: () => P031Recovery.assertIdle(),
  reviewIdle: () => P03Review.standaloneAllowed()
});
