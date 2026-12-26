import type { BookChoice } from "@/features/appointments/book-screen";
import { QueueBookPage, type QueueBookProblem } from "@/features/queues/book-page";
import { recallsHref } from "@/features/recalls/links";

export type RecallBookPageProps =
  | { status: QueueBookProblem }
  | {
      status: "ready";
      recallId: string;
      patient: { full_name: string; display_id: string };
      types: BookChoice[];
      clinicians: BookChoice[];
      today: string;
    };

export function RecallBookPage(props: RecallBookPageProps) {
  const queue = {
    queueName: "Recalls",
    queueHref: recallsHref("all", 1),
    closedMessage: "This recall is no longer open.",
  };
  if (props.status !== "ready") return <QueueBookPage {...queue} status={props.status} />;
  return (
    <QueueBookPage
      {...queue}
      status="ready"
      patient={props.patient}
      types={props.types}
      clinicians={props.clinicians}
      today={props.today}
      submitUrl={`/api/recalls/${props.recallId}/book`}
      doneUrl={recallsHref("all", 1, "booked")}
    />
  );
}
