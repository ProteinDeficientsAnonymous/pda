export class AuthReplaySkippedError extends Error {
  constructor() {
    super('session refreshed; request not replayed');
    this.name = 'AuthReplaySkippedError';
  }
}
