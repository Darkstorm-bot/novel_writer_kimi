import { Link, useLocation, useParams } from "react-router";
import { 
  BookOpen, 
  Brain, 
  BarChart3, 
  Menu, 
  X,
  Home,
  Settings
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useState } from "react";
import { cn } from "@/lib/utils";

export default function Layout({ children }: { children: React.ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const location = useLocation();
  const { projectId } = useParams();

  const isActive = (path: string) => location.pathname === path;

  const navItems = projectId ? [
    { path: `/project/${projectId}`, label: "Editor", icon: BookOpen },
    { path: `/project/${projectId}/memory`, label: "Memory", icon: Brain },
    { path: `/project/${projectId}/eval`, label: "Evaluation", icon: BarChart3 },
  ] : [];

  return (
    <div className="flex h-screen bg-zinc-950 text-zinc-100 overflow-hidden">
      {/* Sidebar */}
      <aside 
        className={cn(
          "flex flex-col border-r border-zinc-800 bg-zinc-900 transition-all duration-300",
          sidebarOpen ? "w-64" : "w-16"
        )}
      >
        <div className="flex items-center justify-between p-4 border-b border-zinc-800">
          {sidebarOpen && (
            <Link to="/" className="flex items-center gap-2 text-lg font-bold tracking-tight">
              <BookOpen className="w-6 h-6 text-amber-500" />
              <span>Narrative Nexus</span>
            </Link>
          )}
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={() => setSidebarOpen(!sidebarOpen)}
            className="ml-auto"
          >
            {sidebarOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
          </Button>
        </div>

        <nav className="flex-1 p-2 space-y-1">
          <Link to="/">
            <Button 
              variant={isActive("/") ? "secondary" : "ghost"}
              className={cn("w-full justify-start gap-3", !sidebarOpen && "justify-center px-0")}
            >
              <Home className="w-4 h-4" />
              {sidebarOpen && <span>Projects</span>}
            </Button>
          </Link>

          {navItems.map((item) => (
            <Link key={item.path} to={item.path}>
              <Button 
                variant={isActive(item.path) ? "secondary" : "ghost"}
                className={cn("w-full justify-start gap-3", !sidebarOpen && "justify-center px-0")}
              >
                <item.icon className="w-4 h-4" />
                {sidebarOpen && <span>{item.label}</span>}
              </Button>
            </Link>
          ))}
        </nav>

        <div className="p-2 border-t border-zinc-800">
          <Button 
            variant="ghost" 
            className={cn("w-full justify-start gap-3", !sidebarOpen && "justify-center px-0")}
          >
            <Settings className="w-4 h-4" />
            {sidebarOpen && <span>Settings</span>}
          </Button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-auto">
        {children}
      </main>
    </div>
  );
}
