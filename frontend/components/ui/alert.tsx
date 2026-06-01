import * as React from "react";
import { AlertTriangle, CheckCircle2, Info } from "lucide-react";

import { cn } from "@/lib/utils";

type AlertIntent = "info" | "success" | "danger";

const intentStyles: Record<AlertIntent, string> = {
  info: "border-border bg-secondary/40 text-foreground",
  success:
    "border-[hsl(var(--success)/0.4)] bg-[hsl(var(--success)/0.1)] text-foreground",
  danger: "border-[hsl(var(--danger)/0.4)] bg-[hsl(var(--danger)/0.1)] text-foreground",
};

const icons: Record<AlertIntent, React.ElementType> = {
  info: Info,
  success: CheckCircle2,
  danger: AlertTriangle,
};

interface AlertProps {
  intent?: AlertIntent;
  title?: string;
  children?: React.ReactNode;
  className?: string;
}

export function Alert({ intent = "info", title, children, className }: AlertProps) {
  const Icon = icons[intent];
  return (
    <div
      className={cn(
        "flex items-start gap-3 rounded-md border px-4 py-3 text-sm",
        intentStyles[intent],
        className
      )}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0">
        {title && <p className="font-medium">{title}</p>}
        {children && <div className="text-muted-foreground">{children}</div>}
      </div>
    </div>
  );
}
