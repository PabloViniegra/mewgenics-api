/** Copy the text of an element and say so on the button. */
export async function copy(button: HTMLElement, source: HTMLElement) {
  try {
    await navigator.clipboard.writeText(source.textContent.trim());
    button.textContent = "Copied";
  } catch {
    button.textContent = "Select and copy it by hand";
  }
  setTimeout(() => (button.textContent = "Copy"), 2000);
}
