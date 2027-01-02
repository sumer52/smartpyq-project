import * as React from "react"
import { cva } from "class-variance-authority"

import { cn } from "@/lib/utils"

/**
 * shadcn/ui Button — SmartPYQ theme.
 *
 * Variant tokens map onto the existing design system:
 *   default     → matte champagne primary (btn-primary equivalent)
 *   secondary   → matte charcoal surface on the dark bg (btn-secondary equivalent)
 *   ghost       → transparent, hover surface only
 *   outline     → hairline border, champagne on hover
 *   destructive → red-500 surface for destructive confirmations
 */
const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[11px] text-sm font-medium transition-[background-color,color,scale] duration-150 focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-brand-400/60 focus-visible:ring-offset-2 focus-visible:ring-offset-[#151515] disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default:
          "bg-[var(--action-primary)] text-[#151515] hover:bg-[var(--action-hover)] active:scale-[0.98]",
        secondary:
          "bg-[#272727] text-[#E8E6E0] hover:bg-[#343434]",
        ghost: "text-gray-300 hover:bg-white/5 hover:text-white",
        outline:
          "border border-[#303030] text-brand-300 hover:bg-brand-500/10 hover:text-brand-200",
        destructive:
          "bg-red-500/90 text-white hover:bg-red-500",
        link: "text-brand-300 underline-offset-4 hover:underline",
      },
      size: {
        default: "h-11 px-5 py-2",
        sm: "h-8 rounded-lg px-3 text-xs",
        lg: "h-12 rounded-xl px-7 text-sm",
        icon: "h-11 w-11",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

const Button = React.forwardRef(
  ({ className, variant, size, ...props }, ref) => (
    <button
      className={cn(buttonVariants({ variant, size, className }))}
      ref={ref}
      {...props}
    />
  )
)
Button.displayName = "Button"

export { Button, buttonVariants }
