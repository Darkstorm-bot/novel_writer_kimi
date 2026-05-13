import { useState, useEffect } from "react";
import { Link } from "react-router";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Plus, BookOpen, Loader2 } from "lucide-react";
import { toast } from "sonner";

interface Project {
  project_id: string;
  title: string;
  genre: string;
  total_chapters: number;
  current_chapter: number;
  status: string;
  created_at: string;
}

export default function Dashboard() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [newProject, setNewProject] = useState({ title: "", genre: "Mystery", concept: "", total_chapters: 10 });
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    fetchProjects();
  }, []);

  const fetchProjects = async () => {
    try {
      const res = await fetch("http://localhost:8000/projects");
      const data = await res.json();
      setProjects(data.projects || []);
    } catch (e) {
      toast.error("Failed to load projects");
    } finally {
      setLoading(false);
    }
  };

  const createProject = async () => {
    setCreating(true);
    try {
      const res = await fetch("http://localhost:8000/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newProject)
      });
      const data = await res.json();
      toast.success(`Project "${data.meta.title}" created`);
      setProjects([...projects, data.meta]);
      setNewProject({ title: "", genre: "Mystery", concept: "", total_chapters: 10 });
    } catch (e) {
      toast.error("Failed to create project");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="p-8 max-w-7xl mx-auto">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Projects</h1>
          <p className="text-zinc-400 mt-1">Manage your novel writing projects</p>
        </div>
        
        <Dialog>
          <DialogTrigger asChild>
            <Button className="gap-2">
              <Plus className="w-4 h-4" />
              New Project
            </Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-lg bg-zinc-900 border-zinc-700">
            <DialogHeader>
              <DialogTitle>Create New Novel Project</DialogTitle>
            </DialogHeader>
            <div className="space-y-4 pt-4">
              <div>
                <Label>Title</Label>
                <Input 
                  value={newProject.title}
                  onChange={(e) => setNewProject({...newProject, title: e.target.value})}
                  placeholder="The Mystery of..."
                  className="bg-zinc-800 border-zinc-700"
                />
              </div>
              <div>
                <Label>Genre</Label>
                <Input 
                  value={newProject.genre}
                  onChange={(e) => setNewProject({...newProject, genre: e.target.value})}
                  className="bg-zinc-800 border-zinc-700"
                />
              </div>
              <div>
                <Label>Concept</Label>
                <Textarea 
                  value={newProject.concept}
                  onChange={(e) => setNewProject({...newProject, concept: e.target.value})}
                  placeholder="A detective discovers a conspiracy..."
                  className="bg-zinc-800 border-zinc-700 h-24"
                />
              </div>
              <div>
                <Label>Total Chapters</Label>
                <Input 
                  type="number"
                  value={newProject.total_chapters}
                  onChange={(e) => setNewProject({...newProject, total_chapters: parseInt(e.target.value)})}
                  className="bg-zinc-800 border-zinc-700"
                />
              </div>
              <Button onClick={createProject} disabled={creating} className="w-full">
                {creating ? <Loader2 className="w-4 h-4 animate-spin" /> : "Create Project"}
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <Loader2 className="w-8 h-8 animate-spin text-zinc-500" />
        </div>
      ) : projects.length === 0 ? (
        <Card className="bg-zinc-900 border-zinc-800">
          <CardContent className="p-12 text-center">
            <BookOpen className="w-12 h-12 text-zinc-600 mx-auto mb-4" />
            <p className="text-zinc-400">No projects yet. Create your first novel!</p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((project) => (
            <Link key={project.project_id} to={`/project/${project.project_id}`}>
              <Card className="bg-zinc-900 border-zinc-800 hover:border-amber-500/50 transition-colors cursor-pointer">
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between">
                    <CardTitle className="text-lg">{project.title}</CardTitle>
                    <Badge variant="outline" className="text-xs">
                      {project.genre}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="flex items-center justify-between text-sm text-zinc-400">
                    <span>Chapters: {project.current_chapter || 0}/{project.total_chapters}</span>
                    <Badge 
                      variant={project.status === "active" ? "default" : "secondary"}
                      className="text-xs"
                    >
                      {project.status}
                    </Badge>
                  </div>
                  <div className="mt-3 w-full bg-zinc-800 rounded-full h-2">
                    <div 
                      className="bg-amber-500 h-2 rounded-full transition-all"
                      style={{ width: `${((project.current_chapter || 0) / project.total_chapters) * 100}%` }}
                    />
                  </div>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
