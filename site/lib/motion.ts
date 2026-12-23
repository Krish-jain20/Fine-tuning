/** One curve and a few durations for the whole page. */
export const EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];

/** A parent that brings its children in one after another. */
export const SEQUENCE = {
  off: {},
  on: { transition: { staggerChildren: 0.07 } },
};

/** One line of SQL or one result row. */
export const APPEAR = {
  off: { opacity: 0, y: 6, transition: { duration: 0 } },
  on: { opacity: 1, y: 0, transition: { duration: 0.3, ease: EASE } },
};
