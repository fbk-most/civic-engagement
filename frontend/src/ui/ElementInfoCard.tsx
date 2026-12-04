import type { ElementInfo } from "../pack";
import { tr } from "../i18n/lang";

interface Props {
  info: ElementInfo;
  properties: Record<string, unknown>;
  onClose: () => void;
}

/** What an existing thing on the map is (see FrontendPack.info): read-only,
 * as the current situation is. */
export function ElementInfoCard({ info, properties, onClose }: Props) {
  const facts = info.facts?.(properties) ?? [];
  return (
    <div className="param-form element-info-card">
      <h3>{tr(...info.title)}</h3>
      <p className="element-info-card__kind">{tr("Elemento esistente", "Existing element")}</p>
      {info.text && <p>{tr(...info.text)}</p>}
      {facts.map(({ label, value }) => (
        <p key={label[1]}>
          <strong>{tr(...label)}:</strong> {typeof value === "string" ? value : tr(...value)}
        </p>
      ))}
      <div className="param-form__actions">
        <button type="button" onClick={onClose}>
          {tr("Chiudi", "Close")}
        </button>
      </div>
    </div>
  );
}
