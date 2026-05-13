import { useState, useEffect, useRef, useCallback } from "react";
import { useParams } from "react-router";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { 
  Play, 
  Pause, 
  Save, 
  GitCompare, 
  Eye, 
  Edit3, 
  Loader2,
  CheckCircle2,
  XCircle,
  AlertCircle,
  MessageSquare
} from "lucide-react";
import { toast } from "sonner";

interface Version {
  id: string;
  phase: string;
  critic_score?: number;
  created_at: string;
}

interface ChapterData {
  chapter_num: number;
  versions: Version[];
  active_version: string;
}

interface StreamMessage {
  type: string;
  chapter: number;
  state: string;
  data: any;
  timestamp: string;
}

const STATE_COLORS: Record<string, string> = {
  IDLE: "bg-zinc-500",
  PHASE_01_CONCEPT: "bg-blue-500",
  PHASE_02_OUTLINE: "bg-indigo-500",
  PHASE_03_BEATSHEET: "bg-purple-500",
  PHASE_04_DRAFT_V1: "bg-amber-500",
  PHASE_05_CRITIQUE: "bg-pink-500",
  PHASE_06_REWRITE: "bg-orange-500",
  PHASE_07_POLISH: "bg-emerald-500",
  PHASE_08_CONSISTENCY: "bg-cyan-500",
  PHASE_09_EXPORT: "bg-teal-500",
  HUMAN_GATE: "bg-yellow-500",
  COMMITTED: "bg-green-500",
  ERROR: "bg-red-500",
};

export default function ProjectEditor() {
  const { projectId } = useParams<{ projectId: string }>();
  const [chapters, setChapters] = useState<ChapterData[]>([]);
  const [selectedChapter, setSelectedChapter] = useState(1);
  const [content, setContent] = useState("");
  const [versions, setVersions] = useState<Version[]>([]);
  const [activeVersion, setActiveVersion] = useState("");
  const [generating, setGenerating] = useState(false);
  const [currentState, setCurrentState] = useState("IDLE");
  const [criticScore, setCriticScore] = useState<number | null>(null);
  const [socket, setSocket] = useState<WebSocket | null>(null);
  const [diffText, setDiffText] = useState<string[]>([]);
  const [showDiff, setShowDiff] = useState(false);
  const [compareV1, setCompareV1] = useState("");
  const [compareV2, setCompareV2] = useState("");
  const [logs, setLogs] = useState<StreamMessage[]>([]);

  // WebSocket connection
  useEffect(() => {
    if (!projectId) return;
    
    const ws = new WebSocket(`ws://localhost:8000/projects/${projectId}/stream`);
    
    ws.onopen = () => {
      console.log("WebSocket connected");
    };
    
    ws.onmessage = (event) => {
      const msg: StreamMessage = JSON.parse(event.data);
      setLogs(prev => [...prev, msg]);
      
      if (msg.type === "progress") {
        setCurrentState(msg.state);
        if (msg.data?.critic_score !== undefined) {
          setCriticScore(msg.data.critic_score);
        }
        
        if (msg.state === "COMMITTED") {
          setGenerating(false);
          toast.success(`Chapter ${msg.chapter} complete!`);
          loadChapter(msg.chapter);
        } else if (msg.state === "ERROR") {
          setGenerating(false);
          toast.error(`Chapter ${msg.chapter} failed`);
        }
      }
    };
    
    ws.onclose = () => {
      console.log("WebSocket disconnected");
    };
    
    setSocket(ws);
    
    return () => {
      ws.close();
    };
  }, [projectId]);

  const loadChapter = async (chapterNum: number) => {
    if (!projectId) return;
    try {
      // Load versions
      const vRes = await fetch(`http://localhost:8000/projects/${projectId}/chapters/${chapterNum}`);
      const vData = await vRes.json();
      setVersions(vData.versions || []);
      setActiveVersion(vData.active_version || "");
      
      // Load content
      const cRes = await fetch(`http://localhost:8000/projects/${projectId}/chapters/${chapterNum}/content`);
      if (cRes.ok) {
        const cData = await cRes.json();
        setContent(cData.content || "");
        if (cData.critic_score) setCriticScore(cData.critic_score);
      } else {
        setContent("");
      }
    } catch (e) {
      console.error("Failed to load chapter", e);
    }
  };

  useEffect(() => {
    loadChapter(selectedChapter);
  }, [selectedChapter, projectId]);

  const generateChapter = async () => {
    if (!projectId || generating) return;
    setGenerating(true);
    setCurrentState("PHASE_01_CONCEPT");
    setLogs([]);
    
    try {
      const res = await fetch(`http://localhost:8000/projects/${projectId}/chapters`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chapter_num: selectedChapter })
      });
      
      if (!res.ok) throw new Error("Failed to start generation");
      toast.info(`Generating chapter ${selectedChapter}...`);
    } catch (e) {
      toast.error("Failed to start generation");
      setGenerating(false);
    }
  };

  const saveContent = async () => {
    if (!projectId) return;
    toast.success("Content saved (mock)");
  };

  const loadDiff = async () => {
    if (!projectId || !compareV1 || !compareV2) return;
    try {
      const res = await fetch(
        `http://localhost:8000/projects/${projectId}/chapters/${selectedChapter}/diff?v1=${compareV1}&v2=${compareV2}`
      );
      const data = await res.json();
      setDiffText(data.diff || []);
      setShowDiff(true);
    } catch (e) {
      toast.error("Failed to load diff");
    }
  };

  const renderStateBadge = (state: string) => {
    const color = STATE_COLORS[state] || "bg-zinc-500";
    return (
      <Badge className={`${color} text-white border-0`}>
        {state.replace("PHASE_", "").replace("_", " ")}
      </Badge>
    );
  };

  return (
    <div className="flex h-full">
      {/* Sidebar - Chapter List */}
      <div className="w-64 border-r border-zinc-800 bg-zinc-900/50 flex flex-col">
        <div className="p-4 border-b border-zinc-800">
          <h2 className="font-semibold">Chapters</h2>
          <p className="text-xs text-zinc-500 mt-1">Project: {projectId?.slice(0, 20)}...</p>
        </div>
        <div className="flex-1 overflow-auto p-2 space-y-1">
          {Array.from({ length: 10 }, (_, i) => i + 1).map((ch) => (
            <button
              key={ch}
              onClick={() => setSelectedChapter(ch)}
              className={`w-full text-left px-3 py-2 rounded-md text-sm transition-colors ${
                selectedChapter === ch 
                  ? "bg-amber-500/20 text-amber-400 border border-amber-500/30" 
                  : "hover:bg-zinc-800 text-zinc-400"
              }`}
            >
              <div className="flex items-center justify-between">
                <span>Chapter {ch}</span>
                {ch === selectedChapter && currentState !== "IDLE" && (
                  <div className={`w-2 h-2 rounded-full ${STATE_COLORS[currentState] || "bg-zinc-500"} animate-pulse`} />
                )}
              </div>
            </button>
          ))}
        </div>
        <div className="p-4 border-t border-zinc-800">
          <Button 
            onClick={generateChapter} 
            disabled={generating}
            className="w-full gap-2 bg-amber-600 hover:bg-amber-700"
          >
            {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            {generating ? "Generating..." : "Generate"}
          </Button>
        </div>
      </div>

      {/* Main Editor */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-zinc-800">
          <div className="flex items-center gap-4">
            <h1 className="text-xl font-semibold">Chapter {selectedChapter}</h1>
            {renderStateBadge(currentState)}
            {criticScore !== null && (
              <Badge 
                variant={criticScore >= 7 ? "default" : "destructive"}
                className="gap-1"
              >
                {criticScore >= 7 ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                Score: {criticScore.toFixed(1)}
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={saveContent} className="gap-2">
              <Save className="w-4 h-4" />
              Save
            </Button>
          </div>
        </div>

        {/* Tabs */}
        <Tabs defaultValue="editor" className="flex-1 flex flex-col">
          <TabsList className="mx-6 mt-4 w-auto justify-start bg-zinc-800/50">
            <TabsTrigger value="editor" className="gap-2">
              <Edit3 className="w-4 h-4" />
              Editor
            </TabsTrigger>
            <TabsTrigger value="preview" className="gap-2">
              <Eye className="w-4 h-4" />
              Preview
            </TabsTrigger>
            <TabsTrigger value="versions" className="gap-2">
              <GitCompare className="w-4 h-4" />
              Versions
            </TabsTrigger>
            <TabsTrigger value="logs" className="gap-2">
              <MessageSquare className="w-4 h-4" />
              Pipeline Logs
            </TabsTrigger>
          </TabsList>

          <TabsContent value="editor" className="flex-1 m-0">
            <div className="flex h-full">
              <div className="flex-1 p-6">
                <Textarea
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  className="h-full bg-zinc-900 border-zinc-700 font-mono text-sm leading-relaxed resize-none"
                  placeholder="Chapter content will appear here after generation..."
                />
              </div>
              {/* Critic Annotations Sidebar */}
              <div className="w-72 border-l border-zinc-800 bg-zinc-900/30 p-4 overflow-auto">
                <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 text-amber-500" />
                  Critic Notes
                </h3>
                {criticScore !== null && criticScore < 7 ? (
                  <div className="space-y-2">
                    <Card className="bg-red-950/30 border-red-800/50">
                      <CardContent className="p-3 text-xs">
                        <p className="text-red-400 font-medium">Score below threshold ({criticScore.toFixed(1)} &lt; 7.0)</p>
                        <p className="text-zinc-400 mt-1">Rewrite triggered automatically</p>
                      </CardContent>
                    </Card>
                  </div>
                ) : criticScore && criticScore >= 7 ? (
                  <p className="text-sm text-emerald-400">Chapter passed critique</p>
                ) : (
                  <p className="text-sm text-zinc-500">No critique data yet</p>
                )}
              </div>
            </div>
          </TabsContent>

          <TabsContent value="preview" className="flex-1 m-0 p-6 overflow-auto">
            <div className="max-w-3xl mx-auto prose prose-invert prose-zinc">
              {content ? (
                content.split('\n').map((para, i) => (
                  <p key={i} className="mb-4 leading-relaxed">{para}</p>
                ))
              ) : (
                <p className="text-zinc-500 text-center py-12">No content to preview</p>
              )}
            </div>
          </TabsContent>

          <TabsContent value="versions" className="flex-1 m-0 p-6 overflow-auto">
            <div className="max-w-4xl mx-auto space-y-6">
              {/* Version List */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {versions.map((v) => (
                  <Card key={v.id} className={`bg-zinc-900 border-zinc-800 ${v.id === activeVersion ? 'border-amber-500/50' : ''}`}>
                    <CardHeader className="pb-2">
                      <div className="flex items-center justify-between">
                        <CardTitle className="text-sm">{v.id}</CardTitle>
                        {v.id === activeVersion && <Badge className="bg-amber-600">Active</Badge>}
                      </div>
                    </CardHeader>
                    <CardContent className="text-xs space-y-1">
                      <p className="text-zinc-400">Phase: {v.phase}</p>
                      {v.critic_score !== undefined && (
                        <p className={v.critic_score >= 7 ? "text-emerald-400" : "text-red-400"}>
                          Score: {v.critic_score}
                        </p>
                      )}
                      <p className="text-zinc-500">{new Date(v.created_at).toLocaleString()}</p>
                    </CardContent>
                  </Card>
                ))}
              </div>

              {/* Diff Tool */}
              <Card className="bg-zinc-900 border-zinc-800">
                <CardHeader>
                  <CardTitle className="text-sm">Compare Versions</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex gap-2">
                    <select 
                      value={compareV1} 
                      onChange={(e) => setCompareV1(e.target.value)}
                      className="bg-zinc-800 border border-zinc-700 rounded px-2 py-1 text-sm"
                    >
                      <option value="">Version A</option>
                      {versions.map(v => <option key={v.id} value={v.id}>{v.id}</option>)}
                    </select>
                    <span className="text-zinc-500 self-center">→</span>
                    <select 
                      value={compareV2} 
                      onChange={(e) => setCompareV2(e.target.value)}
                      className="bg-zinc-800 border border-zinc-700 rounded px-2 py-1 text-sm"
                    >
                      <option value="">Version B</option>
                      {versions.map(v => <option key={v.id} value={v.id}>{v.id}</option>)}
                    </select>
                    <Button size="sm" onClick={loadDiff} disabled={!compareV1 || !compareV2}>
                      <GitCompare className="w-4 h-4 mr-1" />
                      Diff
                    </Button>
                  </div>
                  
                  {showDiff && (
                    <div className="bg-zinc-950 rounded border border-zinc-800 p-4 font-mono text-xs overflow-auto max-h-96">
                      {diffText.map((line, i) => (
                        <div key={i} className={`${
                          line.startsWith('+') ? 'text-emerald-400 bg-emerald-950/30' :
                          line.startsWith('-') ? 'text-red-400 bg-red-950/30' :
                          line.startsWith('@') ? 'text-amber-400' :
                          'text-zinc-400'
                        }`}>
                          {line}
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          <TabsContent value="logs" className="flex-1 m-0 p-6 overflow-auto">
            <div className="max-w-4xl mx-auto space-y-2">
              {logs.length === 0 ? (
                <p className="text-zinc-500 text-center py-12">No pipeline activity yet</p>
              ) : (
                logs.map((log, i) => (
                  <div key={i} className="flex items-start gap-3 p-3 rounded bg-zinc-900 border border-zinc-800 text-sm">
                    <div className={`w-2 h-2 rounded-full mt-1.5 ${STATE_COLORS[log.state] || "bg-zinc-500"}`} />
                    <div className="flex-1">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-zinc-300">{log.state}</span>
                        <span className="text-xs text-zinc-500">
                          {new Date(log.timestamp).toLocaleTimeString()}
                        </span>
                      </div>
                      {log.data && Object.keys(log.data).length > 0 && (
                        <pre className="mt-1 text-xs text-zinc-500 overflow-auto">
                          {JSON.stringify(log.data, null, 2)}
                        </pre>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}
