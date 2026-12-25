/** Outlines on a 24 by 24 grid. Decoration only: the text beside one carries the meaning. */
const PATHS = {
  account: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M4.5 20a7.5 7.5 0 0 1 15 0",
  approvals: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M8.5 12.2l2.4 2.4 4.6-5",
  calls:
    "M6.5 3.5h3l1.5 4.2-2 1.6a12 12 0 0 0 5.7 5.7l1.6-2 4.2 1.5v3a2 2 0 0 1-2.2 2A17 17 0 0 1 4.5 5.7a2 2 0 0 1 2-2.2",
  check: "m5 12.5 4.5 4.5L19 7",
  close: "M6 6l12 12M18 6 6 18",
  contacts:
    "M5 4h13v16H5zM5 8H3M5 12H3M5 16H3M11.5 11.5a2 2 0 1 0 0-4 2 2 0 0 0 0 4M8 16.5a3.5 3.5 0 0 1 7 0",
  copy: "M8.5 8.5h11v11h-11zM15.5 8.5v-4h-11v11h4",
  dots: "M5 12h.01M12 12h.01M19 12h.01",
  down: "m7 10 5 5 5-5",
  edit: "m4 20 1-4L16 5l3 3L8 19zM14 7l3 3",
  eye: "M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6",
  file: "M6 3.5h8l4 4v13H6zM14 3.5v4h4M9 13h6M9 16.5h6",
  filter: "M4 7h16M7 12h10M10 17h4",
  hang_up: "M4 14.5v-2q8-5 16 0v2l-4 1-.8-2.6q-3.2-1-6.4 0L8 15.5z",
  history: "M4.5 12a7.5 7.5 0 1 0 2.4-5.5M4.5 4.5v4h4M12 8v4l3 2",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 11v5M12 8v.01",
  left: "m14.5 6-6 6 6 6",
  mic: "M12 14.5a3 3 0 0 0 3-3v-5a3 3 0 0 0-6 0v5a3 3 0 0 0 3 3M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3",
  mic_off:
    "M9 9v2.5a3 3 0 0 0 5 2.2M15 11V6.5a3 3 0 0 0-5.8-1M5.5 11.5a6.5 6.5 0 0 0 10.8 4.9M18.5 11.5q0 1-.3 2M12 18v3M4 4l16 16",
  more: "M4 7h16M4 12h16M4 17h16",
  orders: "M6 3.5h12v17l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6",
  pause: "M7 5.5h3.5v13H7zM13.5 5.5H17v13h-3.5z",
  play: "M8 5.5v13L18.5 12z",
  playbooks: "M5 4h10l4 4v12H5zM9 11h6M9 15h6",
  products: "M4 7.5 12 3l8 4.5v9L12 21l-8-4.5zM4 7.5l8 4.5 8-4.5M12 12v9",
  right: "m9.5 6 6 6-6 6",
  search: "M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13M20 20l-4.8-4.8",
  sign_out: "M10 4H5v16h5M9.5 12H20m-4-4 4 4-4 4",
  stop: "M7 7h10v10H7z",
  team: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M2.5 20a6.5 6.5 0 0 1 13 0M16 4.3a3.5 3.5 0 0 1 0 6.4M18 14.2a6.5 6.5 0 0 1 3.5 5.8",
  today: "M5 5.5h14v15H5zM5 10h14M9 3.5v4M15 3.5v4M9 14.5h2",
  upload: "M12 16V5M7.5 9.5 12 5l4.5 4.5M5 20h14",
  warning: "M12 4 2.8 19.5h18.4zM12 10v4.5M12 17v.01",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name }: { name: IconName }) {
  return (
    <svg className={`icon icon-${name}`} viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
