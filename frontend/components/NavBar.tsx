"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/chat", label: "Chat" },
  { href: "/products", label: "Products" },
  { href: "/compare", label: "Compare" },
  { href: "/visual-search", label: "Visual search" },
  { href: "/costs", label: "Costs" },
];

export default function NavBar() {
  const pathname = usePathname();

  return (
    <div className="sticky top-0 z-20 flex justify-center px-4 pt-4">
      <nav className="glass flex gap-1 rounded-full px-2 py-1.5 text-sm">
        {LINKS.map((link) => {
          const active = pathname?.startsWith(link.href);
          return (
            <Link
              key={link.href}
              href={link.href}
              className={
                "rounded-full px-4 py-1.5 font-medium transition-colors " +
                (active
                  ? "gradient-primary glossy text-white"
                  : "text-neutral-600 dark:text-neutral-300 hover:bg-white/40 dark:hover:bg-white/10")
              }
            >
              {link.label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
