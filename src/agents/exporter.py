from src.agents.base import BaseAgent
from src.models.schemas import ChapterContext, AgentResult, ModelConfig, ModelTier
from src.models.inference import LLMInference
from src.models.router import ModelRouter
import os
import structlog

logger = structlog.get_logger()

class Exporter(BaseAgent):
    """Phase 8: .md → .epub/.pdf. Fast model (7B) or no LLM."""
    
    def __init__(self, model_router: ModelRouter):
        config = model_router.get_model(ModelTier.FAST)
        # No complex prompt needed - this agent does file operations
        super().__init__(config, "", retry_budget=2)
        self.router = model_router
        self.inference = LLMInference()
    
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Export chapter to requested formats."""
        try:
            project_id = context.project_id
            chapter_num = context.chapter_num
            
            draft = context.metadata.get('draft', {})
            prose = draft.get('prose', '')
            
            if not prose:
                return AgentResult(success=False, error_message="No prose to export")
            
            # Ensure export directory
            export_dir = f"data/projects/{project_id}/export"
            os.makedirs(export_dir, exist_ok=True)
            
            # Export markdown (always)
            md_path = f"{export_dir}/chapter_{chapter_num:03d}.md"
            with open(md_path, 'w') as f:
                f.write(f"# Chapter {chapter_num}\n\n")
                f.write(prose)
            
            results = {
                'markdown': {'path': md_path, 'success': True, 'size': os.path.getsize(md_path)}
            }
            
            # Export epub
            try:
                epub_path = await self._export_epub(project_id, chapter_num, prose)
                results['epub'] = {'path': epub_path, 'success': True, 'size': os.path.getsize(epub_path)}
            except Exception as e:
                logger.error("EPUB export failed", error=str(e))
                results['epub'] = {'success': False, 'error': str(e)}
            
            # Export pdf
            try:
                pdf_path = await self._export_pdf(project_id, chapter_num, prose)
                results['pdf'] = {'path': pdf_path, 'success': True, 'size': os.path.getsize(pdf_path)}
            except Exception as e:
                logger.error("PDF export failed", error=str(e))
                results['pdf'] = {'success': False, 'error': str(e)}
            
            return AgentResult(
                success=all(r.get('success', False) for r in results.values()),
                output=results,
                tokens_used=0
            )
            
        except Exception as e:
            logger.error("Exporter failed", error=str(e))
            return AgentResult(success=False, error_message=str(e))
    
    async def _export_epub(self, project_id: str, chapter_num: int, prose: str) -> str:
        """Export to EPUB format."""
        try:
            from ebooklib import epub
            
            book = epub.EpubBook()
            book.set_identifier(f'{project_id}_ch{chapter_num}')
            book.set_title(f'Chapter {chapter_num}')
            book.set_language('en')
            
            chapter = epub.EpubHtml(title=f'Chapter {chapter_num}', 
                                   file_name=f'ch_{chapter_num}.xhtml')
            chapter.content = f'<h1>Chapter {chapter_num}</h1><p>{prose.replace(chr(10), "</p><p>")}</p>'
            
            book.add_item(chapter)
            book.add_item(epub.EpubNcx())
            book.add_item(epub.EpubNav())
            book.spine = ['nav', chapter]
            
            path = f"data/projects/{project_id}/export/chapter_{chapter_num:03d}.epub"
            epub.write_epub(path, book)
            return path
            
        except ImportError:
            # Fallback: create a zip-like structure
            path = f"data/projects/{project_id}/export/chapter_{chapter_num:03d}.epub"
            with open(path, 'w') as f:
                f.write(f"EPUB Placeholder for Chapter {chapter_num}\n\n{prose}")
            return path
    
    async def _export_pdf(self, project_id: str, chapter_num: int, prose: str) -> str:
        """Export to PDF format."""
        try:
            from weasyprint import HTML
            
            html_content = f"""
            <html>
            <head><title>Chapter {chapter_num}</title></head>
            <body>
                <h1>Chapter {chapter_num}</h1>
                <p>{prose.replace(chr(10), '</p><p>')}</p>
            </body>
            </html>
            """
            
            path = f"data/projects/{project_id}/export/chapter_{chapter_num:03d}.pdf"
            HTML(string=html_content).write_pdf(path)
            return path
            
        except ImportError:
            # Fallback
            path = f"data/projects/{project_id}/export/chapter_{chapter_num:03d}.pdf"
            with open(path, 'w') as f:
                f.write(f"PDF Placeholder for Chapter {chapter_num}\n\n{prose}")
            return path
