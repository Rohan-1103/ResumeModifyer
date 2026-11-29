import { FileText, LockKeyhole, ScanLine, ShieldCheck } from "lucide-react";
import { ConnectionStatus } from "@/components/connection-status";
import Link from "next/link";

export default function Home() {
  return <div className="min-h-screen bg-background">
    <header className="border-b border-border bg-card">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-5">
        <Link href="/" aria-label="Resume Modifier home" className="flex items-center gap-2.5 font-semibold tracking-tight">
          <span className="flex h-8 w-8 items-center justify-center rounded-md bg-primary text-primary-foreground">
            <FileText aria-hidden="true" className="h-4 w-4" />
          </span>Resume Modifier
        </Link>
        <span className="rounded-full border border-border px-3 py-1 text-xs text-muted-foreground">Early preview</span>
      </div>
    </header>
    <main id="main" className="mx-auto max-w-5xl px-6 py-16 sm:py-24">
      <p className="mb-4 text-xs font-semibold tracking-[0.16em] text-primary uppercase">Your experience. Your words.</p>
      <h1 className="max-w-2xl text-4xl leading-tight font-semibold tracking-tight sm:text-5xl">
        A resume that fits<br className="hidden sm:block" /> your next chapter.
      </h1>
      <p className="mt-5 max-w-xl text-base leading-7 text-muted-foreground">
        A thoughtful way to tailor your resume to a role, with your original experience at the center.
      </p>
      <section aria-labelledby="workspace-heading" className="mt-10 rounded-lg border border-border bg-card p-6 sm:p-8">
        <div className="mb-6 flex items-start gap-4">
          <div className="rounded-md bg-muted p-3"><FileText aria-hidden="true" className="h-6 w-6 text-muted-foreground" /></div>
          <div>
            <h2 id="workspace-heading" className="text-lg font-semibold">Your workspace is coming soon</h2>
            <p className="mt-1 max-w-lg text-sm leading-6 text-muted-foreground">
              Resume upload and tailoring aren’t available in this preview. No document has been uploaded or stored.
            </p>
          </div>
        </div>
        <ConnectionStatus />
      </section>
      <section aria-label="Our design principles" className="mt-8 grid gap-6 sm:grid-cols-3">
        {[{ Icon: ScanLine, title: "Keep your design", text: "Built around the resume you already have." },
          { Icon: ShieldCheck, title: "Review each change", text: "You stay in control of your words." },
          { Icon: LockKeyhole, title: "Protect your experience", text: "Your professional history is the source of truth." }].map(({ Icon, title, text }) =>
          <div key={title}><Icon aria-hidden="true" className="mb-3 h-5 w-5 text-muted-foreground" />
            <h3 className="text-sm font-medium">{title}</h3><p className="mt-1 text-sm leading-6 text-muted-foreground">{text}</p></div>)}
      </section>
    </main>
    <footer className="mx-auto max-w-5xl px-6 pb-8 text-xs text-muted-foreground">Made for careful, considered applications.</footer>
  </div>;
}
