// shadcn/ui Button pattern, adapted to ResolveAI's density and theme.
import type { ComponentProps } from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import { clsx } from "clsx";
const variants = cva("btn transition-colors disabled:pointer-events-none", {
  variants: {
    variant: { primary: "", secondary: "secondary", ghost: "quiet" },
  },
  defaultVariants: { variant: "primary" },
});
export function Button({
  asChild,
  variant,
  className,
  ...props
}: ComponentProps<"button"> &
  VariantProps<typeof variants> & { asChild?: boolean }) {
  const Tag = asChild ? Slot : "button";
  return (
    <Tag
      className={twMerge(clsx(variants({ variant }), className))}
      {...props}
    />
  );
}
