const TELL_SERVER_EVERY_MS = 30_000;

/** Remembers when the person last did something, and when the server last heard about it. */
export class ActivityClock {
  private lastActive = Date.now();
  private lastTold = Date.now();

  /** Every request to the server counts as activity on both sides. */
  serverWasTold() {
    this.lastActive = Date.now();
    this.lastTold = Date.now();
  }

  /** Someone clicked or typed. Returns true when the server should be told about it. */
  personIsHere(): boolean {
    this.lastActive = Date.now();
    return Date.now() - this.lastTold > TELL_SERVER_EVERY_MS;
  }

  idleMs(): number {
    return Date.now() - this.lastActive;
  }
}
