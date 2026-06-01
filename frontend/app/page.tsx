import Link from "next/link";
import {
  FlaskConical,
  Gauge,
  ShieldAlert,
  GitPullRequestArrow,
  Trophy,
  Server,
  ArrowRight,
  Github,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

const FEATURES = [
  {
    icon: Gauge,
    title: "20+ evaluation metrics",
    body: "Hallucination, factuality, RAG faithfulness, context precision/recall, toxicity, bias, PII leakage — scored with a configurable LLM-as-judge pipeline.",
  },
  {
    icon: ShieldAlert,
    title: "Red-teaming harness",
    body: "10 attack categories — prompt injection, jailbreaks, data exfiltration — with risk heatmaps and severity gating. Benign proxy payloads only.",
  },
  {
    icon: GitPullRequestArrow,
    title: "CI regression gates",
    body: "Fail a pull request when hallucination rate, safety failures, or any metric regresses past your threshold. GitHub Actions + CLI included.",
  },
  {
    icon: Trophy,
    title: "Model leaderboard",
    body: "Rank providers across runs by hallucination rate, relevance, safety, cost per 1k tokens, and p95 latency.",
  },
  {
    icon: Server,
    title: "Deployable platform",
    body: "FastAPI + async SQLAlchemy + Celery-ready workers, a Next.js dashboard, and a one-command Docker Compose stack.",
  },
  {
    icon: FlaskConical,
    title: "Multi-provider",
    body: "OpenAI, Anthropic, Gemini, Ollama, or any OpenAI-compatible endpoint behind a single client abstraction.",
  },
];

export default function LandingPage() {
  return (
    <div className="grid-bg min-h-screen">
      <div className="hero-glow">
        {/* Nav */}
        <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <FlaskConical className="h-5 w-5" />
            </span>
            <span className="text-lg font-semibold tracking-tight">EvalForge AI</span>
          </div>
          <nav className="flex items-center gap-3">
            <a
              href="https://github.com/sayujsawant-max/-LLM-Evaluation-Red-Teaming-Suite"
              target="_blank"
              rel="noreferrer"
              className="hidden items-center gap-2 text-sm text-muted-foreground hover:text-foreground sm:flex"
            >
              <Github className="h-4 w-4" />
              GitHub
            </a>
            <Link href="/dashboard">
              <Button size="sm">Open App</Button>
            </Link>
          </nav>
        </header>

        {/* Hero */}
        <section className="mx-auto max-w-4xl px-6 pb-24 pt-20 text-center">
          <Badge variant="secondary" className="mb-6">
            LLM Evaluation & Red-Teaming Suite
          </Badge>
          <h1 className="text-balance text-5xl font-bold tracking-tight sm:text-6xl">
            Measure, break, and improve your LLM systems.
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-balance text-lg text-muted-foreground">
            EvalForge is the observability layer for production LLM applications.
            Benchmark hallucination and RAG faithfulness, run adversarial red-team
            attacks, track regressions, and gate every release in CI.
          </p>
          <div className="mt-10 flex items-center justify-center gap-3">
            <Link href="/dashboard">
              <Button size="lg">
                Launch the dashboard
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <a
              href="https://github.com/sayujsawant-max/-LLM-Evaluation-Red-Teaming-Suite"
              target="_blank"
              rel="noreferrer"
            >
              <Button size="lg" variant="outline">
                <Github className="h-4 w-4" />
                Star on GitHub
              </Button>
            </a>
          </div>
        </section>
      </div>

      {/* Features */}
      <section className="mx-auto max-w-6xl px-6 pb-24">
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, body }) => (
            <div
              key={title}
              className="rounded-lg border border-border bg-card/60 p-6 transition-colors hover:border-primary/40"
            >
              <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="font-semibold">{title}</h3>
              <p className="mt-2 text-sm text-muted-foreground">{body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Workflow strip */}
      <section className="mx-auto max-w-6xl px-6 pb-28">
        <div className="rounded-xl border border-border bg-card/60 p-8 text-center">
          <h2 className="text-2xl font-semibold tracking-tight">
            Dataset → Evaluation → Red-team → CI gate
          </h2>
          <p className="mx-auto mt-3 max-w-2xl text-sm text-muted-foreground">
            Curate or synthetically generate datasets, define evaluation suites across
            20+ metrics, run asynchronous batched jobs, and turn the results into
            pass/fail release gates.
          </p>
          <Link href="/dashboard" className="mt-6 inline-block">
            <Button>
              Explore the platform
              <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </section>

      <footer className="border-t border-border py-8 text-center text-sm text-muted-foreground">
        EvalForge AI · MIT Licensed · Built for production LLM evaluation
      </footer>
    </div>
  );
}
