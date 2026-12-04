import { useEffect } from "react";
import type { AccessState } from "../access";
import { tr, useLang } from "../i18n/lang";
import { activePack } from "../pack";
import { LangSwitch } from "./LangSwitch";
import { TeamBadge } from "./TeamBadge";

/** How often a closed team's screen asks whether it was reopened. */
const REOPEN_POLL_MS = 10_000;

/** The team's phase is a closed one (civic_engagement/phases.py): the
 * process is over, and its screens show only this. They ask now and then
 * whether the manager moved the team to another phase, to come back by
 * themselves. */
export function ClosingPage({ access }: { access: AccessState }) {
  const lang = useLang();
  const { refresh } = access;
  useEffect(() => {
    const timer = window.setInterval(refresh, REOPEN_POLL_MS);
    return () => window.clearInterval(timer);
  }, [refresh]);
  return (
    <div className="pin-screen closing-page">
      <div className="pin-screen__lang">
        <LangSwitch lang={lang} />
      </div>
      <div className="pin-screen__form closing-page__box">
        <h1>{activePack().title}</h1>
        <p>{tr("Il percorso è concluso. Grazie per la partecipazione.", "The process is over. Thank you for taking part.")}</p>
        {access.mechanism === "pin" && <TeamBadge access={access} />}
      </div>
    </div>
  );
}
