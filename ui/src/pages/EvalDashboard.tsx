import { useState } from "react";
import { useParams } from "react-router";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { BarChart3, TrendingUp, TrendingDown, Minus } from "lucide-react";

interface ChapterScore {
  chapter: number;
  version: string;
  score: number;
  phase: string;
  latency_ms: number;
  tokens: number;
}

export default function EvalDashboard() {
  const { projectId } = useParams<{ projectId: string }>();
  const [scores] = useState<ChapterScore[]>([
    { chapter: 1, version: "v001", score: 6.2, phase: "PHASE_04_DRAFT_V1", latency_ms: 45000, tokens: 3500 },
    { chapter: 1, version: "v002", score: 7.8, phase: "PHASE_06_REWRITE", latency_ms: 52000, tokens: 4200 },
    { chapter: 1, version: "v003", score: 8.1, phase: "PHASE_07_POLISH", latency_ms: 18000, tokens: 2800 },
  ]);

  const avgScore = scores.length > 0 
    ? scores.reduce((a, b) => a + b.score, 0) / scores.length 
    : 0;

  const bestScore = scores.length > 0 
    ? Math.max(...scores.map(s => s.score)) 
    : 0;

  const totalTokens = scores.reduce((a, b) => a + b.tokens, 0);
  const totalLatency = scores.reduce((a, b) => a + b.latency_ms, 0);

  return (
    <div className="p-8 max-w-7xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
          <BarChart3 className="w-8 h-8 text-emerald-500" />
          Evaluation Dashboard
        </h1>
        <p className="text-zinc-400 mt-1">Pipeline metrics, score trends, regression analysis</p>
      </div>

      {/* Metrics Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
        <Card className="bg-zinc-900 border-zinc-800">
          <CardContent className="p-6">
            <p className="text-sm text-zinc-500">Average Score</p>
            <p className={`text-3xl font-bold mt-2 ${avgScore >= 7 ? 'text-emerald-400' : avgScore >= 5 ? 'text-amber-400' : 'text-red-400'}`}>
              {avgScore.toFixed(1)}
            </p>
            <div className="flex items-center gap-1 mt-1">
              {avgScore >= 7 ? <TrendingUp className="w-4 h-4 text-emerald-500" /> : 
               avgScore >= 5 ? <Minus className="w-4 h-4 text-amber-500" /> : 
               <TrendingDown className="w-4 h-4 text-red-500" />}
              <span className="text-xs text-zinc-500">across {scores.length} versions</span>
            </div>
          </CardContent>
        </Card>

        <Card className="bg-zinc-900 border-zinc-800">
          <CardContent className="p-6">
            <p className="text-sm text-zinc-500">Best Score</p>
            <p className="text-3xl font-bold text-emerald-400 mt-2">{bestScore.toFixed(1)}</p>
            <p className="text-xs text-zinc-500 mt-1">
              {scores.find(s => s.score === bestScore)?.version || "N/A"}
            </p>
          </CardContent>
        </Card>

        <Card className="bg-zinc-900 border-zinc-800">
          <CardContent className="p-6">
            <p className="text-sm text-zinc-500">Total Tokens</p>
            <p className="text-3xl font-bold text-blue-400 mt-2">{(totalTokens / 1000).toFixed(1)}k</p>
            <p className="text-xs text-zinc-500 mt-1">Across all generations</p>
          </CardContent>
        </Card>

        <Card className="bg-zinc-900 border-zinc-800">
          <CardContent className="p-6">
            <p className="text-sm text-zinc-500">Avg Latency</p>
            <p className="text-3xl font-bold text-purple-400 mt-2">
              {scores.length > 0 ? (totalLatency / scores.length / 1000).toFixed(1) : 0}s
            </p>
            <p className="text-xs text-zinc-500 mt-1">Per generation</p>
          </CardContent>
        </Card>
      </div>

      {/* Score History */}
      <Card className="bg-zinc-900 border-zinc-800 mb-6">
        <CardHeader>
          <CardTitle className="text-lg">Version Score History</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {scores.map((s, i) => (
              <div key={i} className="flex items-center gap-4 p-3 rounded bg-zinc-950 border border-zinc-800">
                <div className="w-16 text-sm font-mono text-zinc-500">{s.version}</div>
                <div className="w-32">
                  <Badge variant="outline" className="text-xs">{s.phase.replace("PHASE_", "")}</Badge>
                </div>
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <div className="flex-1 h-3 bg-zinc-800 rounded-full overflow-hidden">
                      <div 
                        className={`h-full rounded-full ${s.score >= 7 ? 'bg-emerald-500' : s.score >= 5 ? 'bg-amber-500' : 'bg-red-500'}`}
                        style={{ width: `${(s.score / 10) * 100}%` }}
                      />
                    </div>
                    <span className={`text-sm font-bold w-10 text-right ${s.score >= 7 ? 'text-emerald-400' : s.score >= 5 ? 'text-amber-400' : 'text-red-400'}`}>
                      {s.score.toFixed(1)}
                    </span>
                  </div>
                </div>
                <div className="w-24 text-xs text-zinc-500 text-right">
                  {(s.latency_ms / 1000).toFixed(1)}s
                </div>
                <div className="w-20 text-xs text-zinc-500 text-right">
                  {(s.tokens / 1000).toFixed(1)}k tok
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Regression Info */}
      <Card className="bg-zinc-900 border-zinc-800">
        <CardHeader>
          <CardTitle className="text-lg">Regression Test Suite</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-3 gap-4 text-center">
            <div className="p-4 rounded bg-zinc-950 border border-zinc-800">
              <p className="text-2xl font-bold text-emerald-400">10</p>
              <p className="text-sm text-zinc-500 mt-1">Test Chapters</p>
            </div>
            <div className="p-4 rounded bg-zinc-950 border border-zinc-800">
              <p className="text-2xl font-bold text-blue-400">3</p>
              <p className="text-sm text-zinc-500 mt-1">Golden References</p>
            </div>
            <div className="p-4 rounded bg-zinc-950 border border-zinc-800">
              <p className="text-2xl font-bold text-purple-400">p &lt; 0.05</p>
              <p className="text-sm text-zinc-500 mt-1">Significance Target</p>
            </div>
          </div>
          <p className="text-sm text-zinc-500 text-center">
            Run regression with <code className="bg-zinc-800 px-2 py-1 rounded">pytest tests/test_harness/</code>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
