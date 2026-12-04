import type { ScenarioInfo } from "../api/types";
import { tr } from "../i18n/lang";

interface Props {
  scenarios: ScenarioInfo[];
  /** The scenario shown; null when the team saved none. */
  shown: string | null;
  onChange: (id: string) => void;
  /** Reads the scenarios again (one saved meanwhile, in another window). */
  onRefresh: () => void;
}

/** Which of the team's saved scenarios is shown (the `savedScenarios`
 * panel): read-only, never loaded into the team's scene. */
export function SavedScenarioPicker({ scenarios, shown, onChange, onRefresh }: Props) {
  const saved = scenarios.filter((scenario) => !scenario.preset);
  if (saved.length === 0 || shown === null) {
    return <span className="saved-scenario-picker saved-scenario-picker--none">{tr("Nessuno scenario salvato", "No saved scenario")}</span>;
  }
  return (
    <label className="saved-scenario-picker">
      <span>{tr("Scenario", "Scenario")}</span>
      <select value={shown} onFocus={onRefresh} onChange={(event) => onChange(event.target.value)}>
        {saved.map((scenario) => (
          <option key={scenario.id} value={scenario.id}>
            {scenario.name}
          </option>
        ))}
      </select>
    </label>
  );
}
