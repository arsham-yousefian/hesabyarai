# Hesabyar AI — Design System

## Design principles

- Persian-first interface with `lang="fa"` and `dir="rtl"`.
- Light theme, deep green brand identity, restrained semantic colors.
- Compact information density with readable typography and touch-friendly controls.
- Components are presentation-only. Business rules, financial calculations and permissions remain in the backend.
- Responsive behavior: desktop sidebar, mobile drawer, horizontally scrollable data tables.

## Tokens

| Token | Value | Use |
|---|---|---|
| `brand-800` | `#173F35` | Primary brand / dark surfaces |
| `brand-500` | `#2F765C` | Accent / active states |
| `page` | `#F5F7F6` | Application background |
| `surface` | `#FFFFFF` | Cards and dialogs |
| `border` | `#E5ECE7` | Component borders |
| `ink` | `#17231E` | Main text |
| `muted` | `#78857F` | Secondary text |

Spacing follows a 4px base rhythm. Common control heights are 32px (small), 40px (medium), and 44px (large). Card radius is 16px; control radius is 12px.

## Typography

Vazirmatn is self-hosted under `public/fonts`. This avoids a runtime dependency on third-party font CDNs. Use `text-xs`, `text-sm`, `text-base`, `text-lg`, and `text-2xl` according to hierarchy. Financial amounts and identifiers should use `.numeric` or `.ltr` to preserve digit ordering.

## Shared components

Import from `@/components/ui`:

- `Button`: `primary`, `secondary`, `outline`, `ghost`, `danger`; sizes `sm`, `md`, `lg`, `icon`; supports `loading` and `fullWidth`.
- `Input`: label, hint, error, leading icon, native input props.
- `Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardContent`.
- `Badge`: `neutral`, `success`, `warning`, `danger`, `info`.
- `Alert`: `success`, `warning`, `danger`, `info`.
- `Modal`: controlled dialog with Escape and backdrop dismissal.
- `Table`, `TableHeader`, `TableBody`, `TableRow`, `TableHead`, `TableCell`.

## Layout and notifications

- `WorkspaceShell` from `@/components/layout/workspace-shell` provides a responsive sidebar and top header.
- Wrap the application with `ToastProvider` (already installed in `app/layout.tsx`).
- Use `useToast()` from `@/components/providers/toast-provider` for transient feedback.

Example:

```tsx
import { Button, Card, CardContent, Input } from "@/components/ui";
import { useToast } from "@/components/providers/toast-provider";

function Example() {
  const { toast } = useToast();
  return (
    <Card>
      <CardContent className="grid gap-4">
        <Input label="نام مشتری" placeholder="نام شرکت" />
        <Button onClick={() => toast({ message: "ذخیره شد", tone: "success" })}>
          ذخیره
        </Button>
      </CardContent>
    </Card>
  );
}
```

## Component preview

Run the frontend and open `/design-system` to inspect the shared tokens and components interactively.

## Accessibility and implementation rules

- Every interactive element must have an accessible name.
- Form errors must be associated with their inputs.
- Do not use color as the only status indicator; always include a text label.
- Modals use `role="dialog"`, `aria-modal`, Escape dismissal and backdrop dismissal.
- Do not show success notifications until the underlying operation actually succeeds.
- Keep financial formatting and all calculations outside these UI primitives.
- Do not use mock values in production screens; the design-system preview route is explicitly a component showcase.
