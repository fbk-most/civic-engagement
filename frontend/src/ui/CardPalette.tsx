import { useState, type CSSProperties } from "react";
import type { CardSpec } from "../api/types";
import { tr } from "../i18n/lang";
import { cardCategoryLabel, cardLabel } from "../i18n/labels";
import { CardIcon } from "./cardIcons";
import { activePack } from "../pack";

interface Props {
  cards: CardSpec[];
  selected: CardSpec | null;
  onSelect: (card: CardSpec | null) => void;
  initiallyCollapsed?: boolean;
  /** Cards not placed in this view (lines and areas, in 3D): marked "2D",
   * picking one takes it to the map. */
  drawnElsewhere?: (card: CardSpec) => boolean;
}

/** The cards, by category, at most one category open at a time (its
 * header closes it again): all of them open
 * would push the panels below off the rail. */
export function CardPalette({ cards, selected, onSelect, initiallyCollapsed = false, drawnElsewhere }: Props) {
  const [collapsed, setCollapsed] = useState(initiallyCollapsed);
  // In the pack's order of the categories.
  const byCategory = activePack()
    .cardCategories.map(({ id, color }) => ({ category: id, color, cards: cards.filter((c) => c.category === id) }))
    .filter((group) => group.cards.length > 0);
  // The selected card's category, else the one last opened (null: all
  // closed), else at first the first.
  const [opened, setOpened] = useState<string | null | undefined>(undefined);
  const open = selected?.category ?? (opened === undefined ? byCategory[0]?.category : opened);

  return (
    <div className="card-palette">
      <button type="button" className="panel-header" onClick={() => setCollapsed((c) => !c)}>
        <h3>{tr("Carte", "Cards")}</h3>
        <span className="panel-header__chevron">{collapsed ? "▸" : "▾"}</span>
      </button>
      {!collapsed && byCategory.map(({ category, color, cards: categoryCards }) => (
        <div key={category} className="card-palette__category" style={{ "--card-color": color } as CSSProperties}>
          <button
            type="button"
            className="card-palette__category-label"
            aria-expanded={category === open}
            onClick={() => {
              // Opening another category, or closing this one, lets go of
              // the card picked in it.
              if (selected) onSelect(null);
              setOpened(category === open ? null : category);
            }}
          >
            <span className="card-palette__category-marker" />
            <span className="card-palette__category-name">{cardCategoryLabel(category)}</span>
            <span className="card-palette__category-count">{categoryCards.length}</span>
            <span className="panel-header__chevron">{category === open ? "▾" : "▸"}</span>
          </button>
          {category === open && <div className="card-palette__row">
            {categoryCards.map((card) => (
              <button
                key={card.card_type}
                type="button"
                className={
                  card.card_type === selected?.card_type ? "card-button card-button--selected" : "card-button"
                }
                style={{ "--card-color": color } as CSSProperties}
                onClick={() => onSelect(card.card_type === selected?.card_type ? null : card)}
              >
                <span className="card-button__icon">
                  <CardIcon cardType={card.card_type} />
                </span>
                <span className="card-button__label">{cardLabel(card)}</span>
                {drawnElsewhere?.(card) && (
                  <span className="card-button__elsewhere" title={tr("Si disegna sulla mappa 2D", "Drawn on the 2D map")}>
                    2D
                  </span>
                )}
              </button>
            ))}
          </div>}
        </div>
      ))}
    </div>
  );
}
