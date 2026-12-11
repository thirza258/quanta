import { Download, LoaderCircle } from "lucide-react";
import { useState } from "react";

import { Button } from "@/design-system";
import { artifactApi } from "@/features/research/model/artifacts";

/**
 * Download a stored lab output (a market simulation, a stream run) as the
 * JSON the server keeps, verified against its SHA-256 on the way out.
 */
export function DownloadArtifact({
  id,
  what,
}: {
  id: string;
  /** What is downloaded, for the accessible name ("simulation"). */
  what: string;
}) {
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  return (
    <>
      <Button
        size="sm"
        disabled={busy}
        aria-label={`Download the ${what} as JSON`}
        title="The stored JSON, verified against its SHA-256"
        icon={
          busy ? (
            <LoaderCircle size={15} className="spin" aria-hidden="true" />
          ) : (
            <Download size={15} aria-hidden="true" />
          )
        }
        onClick={async () => {
          setBusy(true);
          setFailure("");
          try {
            await artifactApi.download(id);
          } catch (e) {
            setFailure((e as Error).message);
          } finally {
            setBusy(false);
          }
        }}
      >
        Download JSON
      </Button>
      {failure ? (
        <span className="dl-error" role="alert">
          {failure}
        </span>
      ) : null}
    </>
  );
}
