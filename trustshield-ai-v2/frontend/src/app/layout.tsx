import './globals.css'
import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'TrustShield AI',
  description: 'AI-first fintech fraud prevention co-pilot',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
