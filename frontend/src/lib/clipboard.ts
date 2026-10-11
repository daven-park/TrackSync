// True when the text reached the clipboard. The write is refused without permission or a secure page, and some browsers
// have no Clipboard API at all (`navigator.clipboard` is then undefined and the call throws): all of that is `false`.
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}
