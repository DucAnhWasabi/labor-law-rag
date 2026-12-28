import { useCallback, useSyncExternalStore } from "react";

/** From here on the question fits in one row. Below: question and "Hỏi câu khác" only. */
export const ROW = "(min-width: 48rem)";
/** From here on the answer stands next to the law. Same value in styles.css. */
export const COLUMNS = "(min-width: 62rem)";

export function useMedia(query: string): boolean {
  const subscribe = useCallback(
    (changed: () => void) => {
      const m = matchMedia(query);
      m.addEventListener("change", changed);
      return () => m.removeEventListener("change", changed);
    },
    [query],
  );
  return useSyncExternalStore(subscribe, () => matchMedia(query).matches);
}
