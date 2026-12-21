import { useSyncExternalStore } from "react";

const never = () => () => {};

/** False until the page's JavaScript runs. Text typed before then can be lost or mixed up. */
export const useReady = () =>
  useSyncExternalStore(
    never,
    () => true,
    () => false,
  );
