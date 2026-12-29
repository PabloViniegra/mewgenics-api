import { meow } from "./sound.ts";

const resets = new WeakMap<HTMLElement, ReturnType<typeof setTimeout>>();

/** Copy the text of an element and say so on the button. */
export async function copy(button: HTMLElement, source: HTMLElement) {
  const announcer = document.getElementById("announcer");
  const say = (label: string, announcement: string) => {
    button.textContent = label;
    if (announcer) announcer.textContent = announcement;
  };
  // A sound that fails must not stop the copy.
  meow().catch(console.warn);
  clearTimeout(resets.get(button));
  let result = "Copied";
  let shown = 2000;
  try {
    await navigator.clipboard.writeText(source.textContent.trim());
  } catch {
    getSelection()?.selectAllChildren(source);
    result = "Selected: copy it by hand";
    shown = 6000;
  }
  say(result, result);
  resets.set(
    button,
    setTimeout(() => say("Copy", ""), shown),
  );
}
