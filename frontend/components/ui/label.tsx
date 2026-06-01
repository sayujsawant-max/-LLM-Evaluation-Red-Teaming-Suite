import * as React from "react";

import { cn } from "@/lib/utils";

const Label = React.forwardRef<
  HTMLLabelElement,
  React.ComponentProps<"label"> & { required?: boolean }
>(({ className, children, required, ...props }, ref) => (
  <label
    ref={ref}
    className={cn("text-sm font-medium leading-none text-foreground/90", className)}
    {...props}
  >
    {children}
    {required && <span className="ml-0.5 text-[hsl(var(--danger))]">*</span>}
  </label>
));
Label.displayName = "Label";

export { Label };
