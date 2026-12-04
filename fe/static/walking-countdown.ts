// The caller cancels this sequence whenever either camera loses readiness.
export function scheduleWalkingStart(show: (seconds: number) => void, start: () => void) {
  function tick(seconds: number) {
    if (seconds === 0) {
      start();
      return;
    }
    show(seconds);
    timer = setTimeout(() => tick(seconds - 1), 1000);
  }
  let timer = setTimeout(() => tick(3), 2000);
  return () => clearTimeout(timer);
}
