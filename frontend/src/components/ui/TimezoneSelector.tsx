const COMMON_TIMEZONES = [
  "UTC",
  "Asia/Shanghai",
  "Asia/Singapore",
  "Asia/Tokyo",
  "America/Los_Angeles",
  "America/New_York",
  "Europe/London",
  "Europe/Berlin",
];

interface TimezoneSelectorProps {
  value: string;
  defaultTimezone?: string | null;
  onChange: (value: string) => void;
}

export function TimezoneSelector({ value, defaultTimezone, onChange }: TimezoneSelectorProps) {
  const options = Array.from(new Set([defaultTimezone || "UTC", ...COMMON_TIMEZONES].filter(Boolean)));

  return (
    <div className="field">
      <label className="field-label">Report Timezone</label>
      <select className="field-control" value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((timezone) => (
          <option key={timezone} value={timezone}>
            {timezone}
          </option>
        ))}
      </select>
    </div>
  );
}
