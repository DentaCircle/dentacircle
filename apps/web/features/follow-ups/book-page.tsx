import type { BookChoice } from "@/features/appointments/book-screen";
import { followUpsHref } from "@/features/follow-ups/links";
import { QueueBookPage, type QueueBookProblem } from "@/features/queues/book-page";

export type FollowUpBookPageProps =
  | { status: QueueBookProblem }
  | {
      status: "ready";
      followUpId: string;
      patient: { full_name: string; display_id: string };
      types: BookChoice[];
      clinicians: BookChoice[];
      today: string;
    };

export function FollowUpBookPage(props: FollowUpBookPageProps) {
  const queue = {
    queueName: "Follow-ups",
    queueHref: followUpsHref("all", 1),
    closedMessage: "This follow-up is no longer open.",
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
      submitUrl={`/api/follow-ups/${props.followUpId}/book`}
      doneUrl={followUpsHref("all", 1, "booked")}
    />
  );
}
