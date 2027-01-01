export const TRAIN_INTERVAL_SECONDS = 12 * 60;
export const TRAIN_WINDOW_SECONDS = 90;

export function formatCountdown(seconds: number): string {
  const total = Math.max(0, Math.ceil(seconds));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return `${minutes}:${String(rest).padStart(2, '0')}`;
}

/** Elapsed time as m:ss, rounded down so it never shows time that has not passed. */
export function formatElapsed(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return `${minutes}:${String(rest).padStart(2, '0')}`;
}

/** Extraction train clock for the raid: arrives every 12 minutes and waits 90 seconds. */
export class RaidClock {
  elapsed = 0;

  update(dt: number) {
    if (Number.isFinite(dt) && dt > 0) this.elapsed += dt;
  }

  private get cycle() {
    return this.elapsed % TRAIN_INTERVAL_SECONDS;
  }

  get windowOpen() {
    return this.cycle >= TRAIN_INTERVAL_SECONDS - TRAIN_WINDOW_SECONDS;
  }

  /** Seconds until the extraction window opens (0 while it is open). */
  get nextWindowIn() {
    return this.windowOpen ? 0 : TRAIN_INTERVAL_SECONDS - TRAIN_WINDOW_SECONDS - this.cycle;
  }

  /** Seconds left in the current extraction window, or 0 when closed. */
  get windowLeft() {
    return this.windowOpen ? TRAIN_INTERVAL_SECONDS - this.cycle : 0;
  }

  /** Progress from 0 to 1 toward the next train, or through the open window. */
  get progress(): number {
    if (this.windowOpen) return Math.min(1, Math.max(0, this.windowLeft / TRAIN_WINDOW_SECONDS));
    const wait = TRAIN_INTERVAL_SECONDS - TRAIN_WINDOW_SECONDS;
    return Math.min(1, Math.max(0, 1 - this.nextWindowIn / wait));
  }

  label(): string {
    return this.windowOpen
      ? `Train here · leaves in ${formatCountdown(this.windowLeft)}`
      : `Next train in ${formatCountdown(this.nextWindowIn)}`;
  }
}
