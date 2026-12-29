const STORED = "meow";
const RATE = 22050;
const SECONDS = 0.75;
const HARMONICS = 14;
/** Samples that share the strength of the harmonics, so that the first click does not wait. */
const STEP = 32;

type Curve = [at: number, value: number][];

// A cat says "m", opens the mouth and closes it again: the pitch and both resonances rise and fall.
const PITCH: Curve = [[0, 480], [0.15, 620], [0.4, 760], [0.7, 640], [1, 400]];
const THROAT: Curve = [[0, 400], [0.12, 500], [0.35, 1300], [0.65, 1400], [1, 600]];
const MOUTH: Curve = [[0, 1300], [0.12, 1700], [0.35, 2800], [0.65, 2200], [1, 1000]];
const LOUDNESS: Curve = [[0, 0], [0.06, 0.3], [0.13, 0.35], [0.28, 1], [0.6, 0.8], [1, 0]];

/** Value of a curve at a moment from 0 to 1, without corners between its points. */
function along(curve: Curve, at: number): number {
  const next = Math.max(1, curve.findIndex(([end]) => end >= at));
  const [from, start] = curve[next - 1]!;
  const [to, end] = curve[next]!;
  const part = (at - from) / (to - from);
  return start + (end - start) * part * part * (3 - 2 * part);
}

const near = (frequency: number, centre: number, width: number) =>
  Math.exp(-(((frequency - centre) / width) ** 2));

/** Our own meow, as samples from -1 to 1. The sounds of the game cannot be used. */
export function meowSamples(): Float32Array<ArrayBuffer> {
  const samples = new Float32Array(RATE * SECONDS);
  const strengths = new Float32Array(HARMONICS + 1);
  let phase = 0;
  let peak = 0;
  for (let i = 0; i < samples.length; i++) {
    const at = i / (samples.length - 1);
    const pitch = along(PITCH, at) * (1 + 0.012 * Math.sin(2 * Math.PI * 7 * at * SECONDS));
    if (i % STEP === 0) {
      const throat = along(THROAT, at);
      const mouth = along(MOUTH, at);
      for (let n = 1; n <= HARMONICS; n++) {
        strengths[n] = near(n * pitch, throat, 450) + 0.6 * near(n * pitch, mouth, 600) + 0.12 / n;
      }
    }
    phase += (2 * Math.PI * pitch) / RATE;
    let sample = 0;
    for (let n = 1; n <= HARMONICS; n++) sample += strengths[n]! * Math.sin(n * phase);
    samples[i] = sample * along(LOUDNESS, at);
    peak = Math.max(peak, Math.abs(samples[i]!));
  }
  return samples.map((sample) => sample / peak);
}

/** The choice of this page, for browsers that do not let it be stored. */
let chosen = true;

export function soundOn(): boolean {
  try {
    const stored = localStorage.getItem(STORED);
    return stored ? stored === "on" : chosen;
  } catch {
    return chosen;
  }
}

function setSound(on: boolean) {
  chosen = on;
  try {
    localStorage.setItem(STORED, on ? "on" : "off");
  } catch (error) {
    console.warn("This browser does not let the page keep the sound choice.", error);
  }
}

let context: AudioContext | undefined;
let buffer: AudioBuffer | undefined;
let playing: AudioBufferSourceNode | undefined;

/** Meow, unless the visitor turned it off. It needs a click: browsers block any other sound. */
export async function meow() {
  if (!soundOn()) return;
  context ??= new AudioContext();
  if (!buffer) {
    const samples = meowSamples();
    buffer = context.createBuffer(1, samples.length, RATE);
    buffer.copyToChannel(samples, 0);
  }
  playing?.stop();
  playing = context.createBufferSource();
  playing.buffer = buffer;
  const volume = context.createGain();
  volume.gain.value = 0.25;
  playing.connect(volume).connect(context.destination);
  playing.start();
  // Phones suspend it when the page goes to the background.
  if (context.state !== "running") await context.resume();
}

/** Let a button turn the meow on and off. */
export function soundButton(button: HTMLElement) {
  const show = () => {
    button.ariaPressed = String(soundOn());
  };
  button.addEventListener("click", () => {
    setSound(!soundOn());
    show();
    if (soundOn()) meow().catch(console.warn);
    else playing?.stop();
  });
  // Another tab, or a page that the back button restores, may have an old choice on show.
  window.addEventListener("storage", show);
  window.addEventListener("pageshow", show);
  show();
}
