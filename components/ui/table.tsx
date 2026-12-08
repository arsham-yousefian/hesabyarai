import * as React from "react";
export function Table({ className = "", children, ...props }: React.TableHTMLAttributes<HTMLTableElement>) {
  return <div className="w-full overflow-x-auto"><table className={`w-full border-collapse text-right text-sm ${className}`} {...props}>{children}</table></div>;
}
export function TableHeader({ className = "", ...props }: React.HTMLAttributes<HTMLTableSectionElement>) {
  return <thead className={`bg-surface-muted text-xs font-semibold text-muted ${className}`} {...props}/>;
}
export function TableBody({ className = "", ...props }: React.HTMLAttributes<HTMLTableSectionElement>) {
  return <tbody className={`divide-y divide-border-subtle ${className}`} {...props}/>;
}
export function TableRow({ className = "", ...props }: React.HTMLAttributes<HTMLTableRowElement>) {
  return <tr className={`transition-colors hover:bg-surface-muted/70 ${className}`} {...props}/>;
}
export function TableHead({ className = "", ...props }: React.ThHTMLAttributes<HTMLTableCellElement>) {
  return <th className={`whitespace-nowrap px-4 py-3 font-semibold ${className}`} {...props}/>;
}
export function TableCell({ className = "", ...props }: React.TdHTMLAttributes<HTMLTableCellElement>) {
  return <td className={`whitespace-nowrap px-4 py-3 text-ink ${className}`} {...props}/>;
}
