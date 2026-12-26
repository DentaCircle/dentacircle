import Link from "next/link";

import { BookScreen, type BookChoice } from "@/features/appointments/book-screen";

export type QueueBookProblem = "forbidden" | "error" | "closed" | "no-clinicians" | "no-types";

type QueueBookPageProps = {
  queueName: string;
  queueHref: string;
  closedMessage: string;
} & (
  | { status: QueueBookProblem }
  | {
      status: "ready";
      patient: { full_name: string; display_id: string };
      types: BookChoice[];
      clinicians: BookChoice[];
      today: string;
      submitUrl: string;
      doneUrl: string;
    }
);

/** The "Book visit" page of a queue row, with a link back to that queue. */
export function QueueBookPage(props: QueueBookPageProps) {
  return (
    <section className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Book visit</h1>
        <Link href={props.queueHref}>{props.queueName}</Link>
      </div>
      {props.status === "forbidden" ? <p role="alert">You do not have access.</p> : null}
      {props.status === "closed" ? <p role="alert">{props.closedMessage}</p> : null}
      {props.status === "no-clinicians" ? <p>No clinicians are set up.</p> : null}
      {props.status === "no-types" ? <p>No appointment types are set up.</p> : null}
      {props.status === "error" ? <p role="alert">Something went wrong.</p> : null}
      {props.status === "ready" ? (
        <BookScreen
          patient={props.patient}
          types={props.types}
          clinicians={props.clinicians}
          today={props.today}
          submitUrl={props.submitUrl}
          doneUrl={props.doneUrl}
          closedMessage={props.closedMessage}
        />
      ) : null}
    </section>
  );
}
