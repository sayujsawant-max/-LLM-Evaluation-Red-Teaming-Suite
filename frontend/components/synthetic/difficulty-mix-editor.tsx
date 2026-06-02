"use client";

import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";

const LEVELS = ["easy", "medium", "hard"] as const;

interface DifficultyMixEditorProps {
  value: Record<string, number>;
  onChange: (value: Record<string, number>) => void;
}

/** Three 0–1 inputs for the easy/medium/hard mix, with a sum hint. */
export function DifficultyMixEditor({ value, onChange }: DifficultyMixEditorProps) {
  const sum = LEVELS.reduce((acc, l) => acc + (Number(value[l]) || 0), 0);
  const balanced = Math.abs(sum - 1) < 0.011;

  function set(level: string, next: number) {
    onChange({ ...value, [level]: next });
  }

  return (
    <div>
      <Label>Difficulty mix</Label>
      <div className="mt-1.5 grid grid-cols-3 gap-3">
        {LEVELS.map((level) => (
          <div key={level}>
            <span className="mb-1 block text-xs capitalize text-muted-foreground">
              {level}
            </span>
            <Input
              type="number"
              min={0}
              max={1}
              step={0.1}
              value={value[level] ?? 0}
              onChange={(e) => set(level, Number(e.target.value))}
            />
          </div>
        ))}
      </div>
      <p
        className={`mt-1.5 text-xs ${
          balanced ? "text-muted-foreground" : "text-[hsl(var(--warning))]"
        }`}
      >
        Sum: {sum.toFixed(2)}
        {balanced
          ? " (proportions are normalized at generation time)"
          : " — values are normalized, but ~1.0 is recommended."}
      </p>
    </div>
  );
}
