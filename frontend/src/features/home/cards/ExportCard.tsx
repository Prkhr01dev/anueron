import { useDownload } from "../../../components/useDownload.ts";
import { Button } from "../../../components/Button.tsx";
import { ErrorNotice } from "../../../components/Notice.tsx";
import { strings } from "../../../strings/index.ts";
import type { CardOf } from "../assistant.ts";
import { exportOf } from "../links.ts";
import { RowCard } from "./RowCard.tsx";

export function ExportCard({ card }: { card: CardOf<"export"> }) {
  const { path, query } = exportOf(card);
  const excel = useDownload(path);
  return (
    <RowCard icon="download" title={card.title} below={<ErrorNotice error={excel.error} />}>
      <Button isBusy={excel.isBusy} onClick={() => excel.submit(query)}>
        {strings.home.cards.download}
      </Button>
    </RowCard>
  );
}
