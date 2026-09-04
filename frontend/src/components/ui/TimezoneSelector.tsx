import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import type { TimezoneInfo } from "../../types/api";

interface TimezoneSelectorProps {
  value: string;
  onChange: (timezone: string) => void;
}

const FALLBACK_TIMEZONES: TimezoneInfo[] = [
  { value: "Asia/Hong_Kong", label: "Hong Kong (HKT)" },
  { value: "Asia/Shanghai", label: "Beijing (CST)" },
  { value: "America/Los_Angeles", label: "Pacific Time (PT)" },
  { value: "UTC", label: "UTC" },
];

export function TimezoneSelector({ value, onChange }: TimezoneSelectorProps) {
  const [timezones, setTimezones] = useState<TimezoneInfo[]>(FALLBACK_TIMEZONES);

  useEffect(() => {
    api.listTimezones()
      .then((response) => {
        if (response.items.length > 0) {
          setTimezones(response.items);
        }
      })
      .catch(() => {
        setTimezones(FALLBACK_TIMEZONES);
      });
  }, []);

  return (
    <div className="field" style={{ minWidth: "190px" }}>
      <label className="field-label">Timezone</label>
      <select className="field-control" value={value} onChange={(event) => onChange(event.target.value)}>
        {timezones.map((timezone) => (
          <option key={timezone.value} value={timezone.value}>
            {timezone.label}
          </option>
        ))}
      </select>
    </div>
  );
}
