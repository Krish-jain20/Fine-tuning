import type { Metadata, Viewport } from "next";
import results from "@/data/results.json";
import { percent } from "@/lib/site";
import "./globals.css";

const { accuracy, questions } = results.test;
const title = "Text-to-SQL: a small model before and after fine-tuning";
const description =
  `A 1.5B open model writes SQL from plain questions. Fine-tuning raised its accuracy from ` +
  `${percent(accuracy.untrained_simple.correct, questions)} to ` +
  `${percent(accuracy.fine_tuned.correct, questions)}. Compare both models on real test questions.`;

export const metadata: Metadata = {
  metadataBase: new URL(process.env.SITE_ORIGIN ?? "http://localhost:3000"),
  title,
  description,
  openGraph: { title, description, type: "website" },
  twitter: { card: "summary_large_image" },
};

export const viewport: Viewport = { themeColor: "#ffffff" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        {/* Charts are drawn in as they scroll into view. Without scripts they must show anyway. */}
        <noscript>
          <style>{`[data-reveal] { transform: none !important; opacity: 1 !important; stroke-dasharray: none !important; }`}</style>
        </noscript>
        {children}
      </body>
    </html>
  );
}
