let audio: AudioContext | null = null;

/** Browsers allow sound only after a click, so this is called by the start button. */
export function prepareAlarm() {
  if (!("AudioContext" in window)) return;
  audio ??= new AudioContext();
  void audio.resume();
}

/** Two short tones, and a phone or tablet vibrates. */
export function playAlarm() {
  navigator.vibrate?.([200, 100, 200]);
  if (!audio) return;
  for (const [start, tone] of [
    [0, 880],
    [0.25, 660],
  ]) {
    const [oscillator, volume] = [audio.createOscillator(), audio.createGain()];
    oscillator.frequency.value = tone;
    volume.gain.value = 0.2;
    oscillator.connect(volume).connect(audio.destination);
    oscillator.start(audio.currentTime + start);
    oscillator.stop(audio.currentTime + start + 0.2);
  }
}
