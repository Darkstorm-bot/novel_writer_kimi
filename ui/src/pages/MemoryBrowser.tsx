import { useState, useEffect } from "react";
import { useParams } from "react-router";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Search, Brain, Users, BookOpen, Loader2 } from "lucide-react";
import { toast } from "sonner";

interface Character {
  name: string;
  known_facts: string[];
  beliefs: string[];
  emotional_state: string;
  voice_fingerprint: string;
  relationships: Record<string, { trust: number; last_interaction?: string }>;
}

interface MemoryResult {
  document: string;
  distance: number;
  metadata: Record<string, any>;
}

export default function MemoryBrowser() {
  const { projectId } = useParams<{ projectId: string }>();
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<MemoryResult[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [episodes, setEpisodes] = useState<any[]>([]);

  useEffect(() => {
    if (!projectId) return;
    loadCharacters();
    loadEpisodes();
  }, [projectId]);

  const loadCharacters = async () => {
    try {
      const res = await fetch(`http://localhost:8000/projects/${projectId}/memory/characters`);
      const data = await res.json();
      const chars = Object.entries(data.characters || {}).map(([name, state]: [string, any]) => ({
        name,
        ...state
      }));
      setCharacters(chars);
    } catch (e) {
      console.error("Failed to load characters", e);
    }
  };

  const loadEpisodes = async () => {
    // Episodes loaded via API - mock for now
    setEpisodes([]);
  };

  const searchMemory = async () => {
    if (!query.trim() || !projectId) return;
    setSearching(true);
    try {
      const res = await fetch(`http://localhost:8000/projects/${projectId}/memory/query?query=${encodeURIComponent(query)}&n=5`);
      const data = await res.json();
      const docs = data.documents || [];
      const dists = data.distances || [];
      const metas = data.metadatas || [];
      
      const formatted: MemoryResult[] = docs[0]?.map((doc: string, i: number) => ({
        document: doc,
        distance: dists[0]?.[i] || 0,
        metadata: metas[0]?.[i] || {}
      })) || [];
      
      setResults(formatted);
    } catch (e) {
      toast.error("Search failed");
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="p-8 max-w-7xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
          <Brain className="w-8 h-8 text-purple-500" />
          Memory Browser
        </h1>
        <p className="text-zinc-400 mt-1">Search vector memory, edit character states, browse episodes</p>
      </div>

      <Tabs defaultValue="search" className="space-y-6">
        <TabsList className="bg-zinc-800/50">
          <TabsTrigger value="search" className="gap-2">
            <Search className="w-4 h-4" />
            Semantic Search
          </TabsTrigger>
          <TabsTrigger value="characters" className="gap-2">
            <Users className="w-4 h-4" />
            Characters
          </TabsTrigger>
          <TabsTrigger value="episodes" className="gap-2">
            <BookOpen className="w-4 h-4" />
            Episodes
          </TabsTrigger>
        </TabsList>

        <TabsContent value="search" className="space-y-4">
          <div className="flex gap-2">
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search memory: 'What did the detective say about the key?'"
              className="bg-zinc-800 border-zinc-700 flex-1"
              onKeyDown={(e) => e.key === "Enter" && searchMemory()}
            />
            <Button onClick={searchMemory} disabled={searching}>
              {searching ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
              Search
            </Button>
          </div>

          {results.length > 0 && (
            <div className="space-y-3">
              {results.map((r, i) => (
                <Card key={i} className="bg-zinc-900 border-zinc-800">
                  <CardContent className="p-4">
                    <div className="flex items-start justify-between mb-2">
                      <Badge variant="outline" className="text-xs">
                        Score: {(1 - r.distance).toFixed(3)}
                      </Badge>
                      {r.metadata?.chapter && (
                        <span className="text-xs text-zinc-500">
                          Chapter {r.metadata.chapter}
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-zinc-300 leading-relaxed">{r.document}</p>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="characters">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {characters.length === 0 ? (
              <p className="text-zinc-500 col-span-2 text-center py-12">No characters defined yet</p>
            ) : (
              characters.map((char) => (
                <Card key={char.name} className="bg-zinc-900 border-zinc-800">
                  <CardHeader className="pb-3">
                    <div className="flex items-center justify-between">
                      <CardTitle className="text-lg">{char.name}</CardTitle>
                      <Badge className="bg-purple-600">{char.emotional_state}</Badge>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3 text-sm">
                    <div>
                      <p className="text-zinc-500 font-medium mb-1">Known Facts</p>
                      <div className="flex flex-wrap gap-1">
                        {char.known_facts?.map((f, i) => (
                          <Badge key={i} variant="outline" className="text-xs">{f}</Badge>
                        )) || <span className="text-zinc-600">None</span>}
                      </div>
                    </div>
                    <div>
                      <p className="text-zinc-500 font-medium mb-1">Beliefs</p>
                      <div className="flex flex-wrap gap-1">
                        {char.beliefs?.map((b, i) => (
                          <Badge key={i} variant="secondary" className="text-xs">{b}</Badge>
                        )) || <span className="text-zinc-600">None</span>}
                      </div>
                    </div>
                    {char.voice_fingerprint && (
                      <div>
                        <p className="text-zinc-500 font-medium mb-1">Voice</p>
                        <p className="text-zinc-400 italic">{char.voice_fingerprint}</p>
                      </div>
                    )}
                    {char.relationships && Object.keys(char.relationships).length > 0 && (
                      <div>
                        <p className="text-zinc-500 font-medium mb-1">Relationships</p>
                        <div className="space-y-1">
                          {Object.entries(char.relationships).map(([name, rel]: [string, any]) => (
                            <div key={name} className="flex items-center justify-between">
                              <span className="text-zinc-400">{name}</span>
                              <div className="flex items-center gap-2">
                                <div className="w-24 h-2 bg-zinc-800 rounded-full overflow-hidden">
                                  <div 
                                    className="h-full bg-emerald-500 rounded-full"
                                    style={{ width: `${(rel.trust || 0.5) * 100}%` }}
                                  />
                                </div>
                                <span className="text-xs text-zinc-500">{(rel.trust || 0.5).toFixed(2)}</span>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </TabsContent>

        <TabsContent value="episodes">
          {episodes.length === 0 ? (
            <p className="text-zinc-500 text-center py-12">No episodes recorded yet</p>
          ) : (
            <div className="space-y-3">
              {episodes.map((ep, i) => (
                <Card key={i} className="bg-zinc-900 border-zinc-800">
                  <CardContent className="p-4">
                    <p className="text-sm text-zinc-300">{ep.summary}</p>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
