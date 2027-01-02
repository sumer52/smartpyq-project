import * as React from "react"
import { cva } from "class-variance-authority"

import { cn } from "@/lib/utils"

/**
 * shadcn/ui Button — SmartPYQ theme.
 *
 * Variant tokens map onto the existing design system:
 *   default     → brand teal primary (btn-primary equivalent)
 *   secondary   → glassy surface on the dark bg (btn-secondary equivalent)
 *   ghost       → transparent, hover surface only
 *   outline     → hairline border, teal on hover
 *   destructive → red-500 surface for destructive confirmations
 */
const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl text-sm font-medium transition-[transform,background-color,box-shadow,color] duration-200 hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.97] [&_svg]:transition-transform hover:[&_svg]:scale-110 focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-brand-400/60 focus-visible:ring-offset-2 focus-visible:ring-offset-[#FFF8EC] disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default:
          "bg-linear-to-b from-brand-500 to-brand-600 text-[#1E2A44] shadow-[0_6px_18px_rgba(15,118,110,0.38)] hover:from-brand-400 hover:to-brand-500 hover:shadow-[0_10px_24px_rgba(15,118,110,0.45)]",
        secondary:
          "bg-[#FFF6E8] border border-[#F0DFC4] text-[#1E2A44] hover:bg-[#FFF6E8] hover:border-accent-300/60 hover:shadow-[0_8px_20px_rgba(0,0,0,0.32)]",
        ghost: "text-gray-300 hover:bg-[#FFF6E8] hover:text-[#9A3412]",
        outline:
          "border border-brand-500/40 text-brand-300 hover:bg-brand-500/10 hover:text-brand-200",
        destructive:
          "bg-red-500/90 text-[#1E2A44] hover:bg-red-500",
        link: "text-brand-300 underline-offset-4 hover:underline",
      },
      size: {
        default: "h-11 px-5 py-2 sm:h-10",
        sm: "h-8 rounded-lg px-3 text-xs",
        lg: "h-12 rounded-xl px-7 text-sm",
        icon: "h-11 w-11 sm:h-9 sm:w-9",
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
