// Shapes on a 24 x 24 grid. Always next to a title or a text, so hidden from screen readers.
const PATHS = {
  warning: "M12 3 2.5 20h19L12 3zM12 10v4.5M12 17.4v.1",
  calendar: "M4 6h16v14H4zM4 10.5h16M8 3v5M16 3v5",
  calendarAlert: "M4 6h16v14H4zM8 3v5M16 3v5M12 10.5v4M12 17v.1",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7.5V12l3 2",
  offline: "M3 3l18 18M5 12.5a10 10 0 0 1 4-2.4M19 12.5a10 10 0 0 0-5.5-2.8M8.5 16a5 5 0 0 1 6 0M2 8.8a15 15 0 0 1 4.3-2.6M22 8.8A15 15 0 0 0 11 5M12 19.5v.1",
  error: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7.5v5.5M12 16.2v.1",
  document: "M6 3h8l4 4v14H6zM14 3v4h4M10 11.5a2 2 0 1 1 2.6 1.9c-.4.2-.6.5-.6 1.1M12 17.4v.1",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" data-icon={name} viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
