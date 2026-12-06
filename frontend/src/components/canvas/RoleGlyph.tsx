import type { NodeRole } from "../../contracts";

const ROLE_PATHS: Record<NodeRole, string> = {
  client:
    "M4 5h16v11H4z M9 20h6 M12 16v4",
  service:
    "M4 7h16v10H4z M8 11h2 M8 14h6",
  api_gateway:
    "M4 12h6 M14 7h6 M14 17h6 M10 12l4-5 M10 12l4 5",
  load_balancer:
    "M3 12h6 M9 12l4-6h8 M9 12l4 6h8",
  database:
    "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3z M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6",
  cache:
    "M13 2 4 14h7l-1 8 9-12h-7z",
  event_broker:
    "M5 5h5v5H5z M14 14h5v5h-5z M10 7.5h4a3 3 0 0 1 3 3V14",
  message_queue:
    "M4 6h16 M4 11h16 M4 16h10",
  object_storage:
    "M4 7l8-4 8 4-8 4z M4 7v10l8 4 8-4V7 M12 11v10",
  worker:
    "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 M19 5l-2 2 M7 17l-2 2",
  cdn:
    "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M3 12h18 M12 3c2.5 2.5 2.5 15 0 18 M12 3c-2.5 2.5-2.5 15 0 18",
  search_index:
    "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M16 16l5 5",
  rate_limiter:
    "M12 3l8 3v5c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6z M9 12l2 2 4-4",
  external_system:
    "M14 4h6v6 M20 4l-9 9 M10 6H5v13h13v-5",
  custom:
    "M12 3l2.4 5.2L20 9l-4 4 1 5.8L12 16l-5 2.8 1-5.8-4-4 5.6-.8z",
};

const ICON_ROLE: Record<string, NodeRole> = {
  server: "service",
  database: "database",
  cache: "cache",
  queue: "message_queue",
  network: "api_gateway",
  workflow: "event_broker",
  storage: "object_storage",
  search: "search_index",
  shield: "rate_limiter",
  globe: "cdn",
  user: "client",
  cloud: "external_system",
};

export function RoleGlyph({
  role,
  iconKey,
  size = 16,
  className,
}: {
  role: NodeRole;
  iconKey?: string | null;
  size?: number;
  className?: string;
}) {
  const resolvedRole =
    iconKey && ICON_ROLE[iconKey] ? ICON_ROLE[iconKey] : role;
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      <path
        d={ROLE_PATHS[resolvedRole]}
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
