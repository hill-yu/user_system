interface DateShortcutsProps {
  onSelect: (startDate: string, endDate: string) => void;
  activeStart?: string;
  activeEnd?: string;
}

function dateToStr(d: Date): string { return d.toISOString().slice(0, 10); }

export function DateShortcuts({ onSelect, activeStart, activeEnd }: DateShortcutsProps) {
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);

  const shortcuts = [
    { label: "Today", start: dateToStr(today), end: dateToStr(today) },
    { label: "Yesterday", start: dateToStr(yesterday), end: dateToStr(yesterday) },
    { label: "Last 7 Days", start: dateToStr(new Date(today.getTime() - 6 * 86400000)), end: dateToStr(today) },
    { label: "Last 30 Days", start: dateToStr(new Date(today.getTime() - 29 * 86400000)), end: dateToStr(today) },
  ];

  return (
    <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
      {shortcuts.map((s) => {
        const isActive = activeStart === s.start && activeEnd === s.end;
        return (
          <button
            key={s.label}
            type="button"
            className={isActive ? "primary-button" : "secondary-button"}
            style={{ padding: "4px 12px", fontSize: "0.82rem" }}
            onClick={() => onSelect(s.start, s.end)}
          >
            {s.label}
          </button>
        );
      })}
    </div>
  );
}
