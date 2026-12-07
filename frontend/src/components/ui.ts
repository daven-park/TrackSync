// Class strings the components share (specs/075 contract). Strings, not components: a new variant is a new constant.
// Small buttons are separate constants because two heights (`h-10` and `h-9`) on one element would be decided by
// Tailwind's output order, not by the class order here.
export const FOCUS =
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-secondary";

export const BUTTON_PRIMARY = `inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-primary px-4 font-semibold text-on-primary hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40 ${FOCUS}`;

export const BUTTON_OUTLINE = `inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-outline-variant bg-surface-container-lowest px-4 font-semibold text-on-surface hover:bg-surface-container disabled:cursor-not-allowed disabled:opacity-40 ${FOCUS}`;

export const BUTTON_PRIMARY_SM = BUTTON_PRIMARY.replace("h-10", "h-9").replace("px-4", "px-3 text-sm");

export const BUTTON_OUTLINE_SM = BUTTON_OUTLINE.replace("h-10", "h-9").replace("px-4", "px-3 text-sm");

export const BUTTON_PRIMARY_LG = BUTTON_PRIMARY.replace("h-10", "h-12").replace("px-4", "w-full px-6 text-base");

export const LINK = `rounded-sm font-semibold text-secondary underline underline-offset-4 hover:no-underline ${FOCUS}`;

export const INPUT =
  "h-10 w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 text-on-surface placeholder:text-on-surface-variant focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-secondary";

export const CARD = "rounded-xl border border-outline-variant bg-surface-container-lowest";

export const ICON = "size-4 shrink-0";
