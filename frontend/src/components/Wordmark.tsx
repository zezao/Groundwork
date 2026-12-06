import { cn } from "../lib/cn";

export interface GroundworkMarkProps {
  size?: number;
  className?: string;
  /** When set, the mark is exposed as an image with this accessible name. */
  title?: string;
}

/**
 * The selected Node-Graph G mark, rebuilt from the brand reference with
 * semantic token classes so it adapts to both themes.
 */
export function GroundworkMark({ size = 24, className, title }: GroundworkMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      role={title === undefined ? undefined : "img"}
      aria-hidden={title === undefined ? true : undefined}
      className={cn("shrink-0", className)}
    >
      {title === undefined ? null : <title>{title}</title>}
      <rect width="40" height="40" rx="10" className="fill-primary" />
      <path
        d="M27 13H15C12.7909 13 11 14.7909 11 17V23C11 25.2091 12.7909 27 15 27H25C27.2091 27 29 25.2091 29 23V20H21"
        fill="none"
        strokeWidth="3.4"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="stroke-on-primary"
      />
      <circle cx="27" cy="13" r="3.3" className="fill-secondary-container" />
      <circle cx="21" cy="20" r="3.3" className="fill-on-primary" />
    </svg>
  );
}

export interface WordmarkProps {
  className?: string;
  /** Optional problem context shown after the wordmark separator. */
  problemTitle?: string;
}

export function Wordmark({ className, problemTitle }: WordmarkProps) {
  return (
    <div className={cn("flex min-w-0 items-center gap-2", className)}>
      <GroundworkMark size={24} />
      <h1 className="m-0 font-headline text-title-md text-on-surface">Groundwork</h1>
      {problemTitle === undefined ? null : (
        <>
          <span aria-hidden="true" className="text-outline-variant">
            /
          </span>
          <span className="truncate font-body text-body-sm text-on-surface-variant">
            {problemTitle}
          </span>
        </>
      )}
    </div>
  );
}
