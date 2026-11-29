import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Resume Modifier",
  description: "Tailor your resume with control over every change.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
