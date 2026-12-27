import Link from "next/link";

type PaginationProps = {
  page: number;
  pageSize: number;
  total: number;
  hrefFor: (page: number) => string;
  label?: string;
};

/** Previous and Next. A direction with no page stays visible as plain text. */
export function Pagination({ page, pageSize, total, hrefFor, label = "Pages" }: PaginationProps) {
  return (
    <nav aria-label={label} className="flex gap-3">
      {page > 1 ? <Link href={hrefFor(page - 1)}>Previous</Link> : <span>Previous</span>}
      {page * pageSize < total ? <Link href={hrefFor(page + 1)}>Next</Link> : <span>Next</span>}
    </nav>
  );
}
