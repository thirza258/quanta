// A queued lab job's state and progress, with a Cancel button (labs item 9).
import { useState } from "react";

import { Button } from "@/design-system";
import {
  type LabJob,
  labJobsApi,
  progressText,
} from "@/features/labs/api/jobs";
import "@/features/labs/components/lab-job.css";

export function LabJobProgress({ job }: { job: LabJob }) {
  const [asked, setAsked] = useState(false);
  const [failure, setFailure] = useState("");

  async function cancel() {
    setAsked(true);
    setFailure("");
    try {
      await labJobsApi.cancel(job.id);
    } catch (error) {
      setAsked(false);
      setFailure((error as Error).message);
    }
  }

  const stoppable = job.state === "queued" || job.state === "running";
  return (
    <div className="lab-job" role="status" aria-live="polite">
      <span>{progressText(job)}</span>
      {stoppable ? (
        <Button size="sm" disabled={asked} onClick={() => void cancel()}>
          {asked ? "Cancelling…" : "Cancel job"}
        </Button>
      ) : null}
      {failure ? <span className="lab-job-error">{failure}</span> : null}
    </div>
  );
}
