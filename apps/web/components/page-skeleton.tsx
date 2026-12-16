/** A neutral page placeholder: a heading bar and one content block, announced to screen readers. */
export function PageSkeleton({ label, announcement }: { label: string; announcement: string }) {
  return (
    <div role="status" aria-label={label} className="space-y-6">
      <span className="sr-only">{announcement}</span>
      <div aria-hidden="true" className="space-y-6 motion-safe:animate-pulse">
        <div className="h-9 w-48 rounded-lg bg-muted" />
        <div className="h-60 rounded-xl bg-muted" />
      </div>
    </div>
  );
}
