
import logging
from typing import List, Dict, Tuple
from dataclasses import dataclass
import PyPDF2
import fitz
from pathlib import Path
from PIL import Image
import io

logger = logging.getLogger(__name__)


@dataclass
class DocumentChunk:
    text: str
    page_number: int
    chunk_id: str
    metadata: Dict
    image_path: str = None


class DocumentProcessor:
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 200, images_dir: str = "page_images"):
        """
        Processes PDF documents and creates chunks with page references.
        Handles technical documents with complex content like diagrams and tables.
        
        Args:
            chunk_size: Target size for each text chunk (in characters)
            chunk_overlap: Number of characters to overlap between chunks
            images_dir: Directory to save extracted page images
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.images_dir = Path(images_dir)
        self.images_dir.mkdir(exist_ok=True)
    
    def extract_text_from_pdf(self, pdf_path: str) -> List[Tuple[int, str]]:
        """
        Extract text from PDF maintaining page information.
        
        Args:
            pdf_path: Path to the PDF file
            
        Returns:
            List of tuples (page_number, text_content)
        """
        pages_text = []
        
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                total_pages = len(pdf_reader.pages)
                
                for page_num in range(total_pages):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    
                    text = self._clean_text(text)
                    
                    if text.strip():
                        pages_text.append((page_num + 1, text))
                    else:
                        logger.warning(f"Page {page_num + 1} contains no extractable text")
                
                return pages_text
                
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {str(e)}")
            raise
    
    def _clean_text(self, text: str) -> str:
        """
        Clean and normalize extracted text.
        
        Args:
            text: Raw text from PDF
            
        Returns:
            Cleaned text
        """
        lines = text.split('\n')
        cleaned_lines = [line.strip() for line in lines if line.strip()]
        return '\n'.join(cleaned_lines)
    
    def extract_page_images(self, pdf_path: str) -> Dict[int, str]:
        """
        Extract images of each page from PDF and save them.
        
        Args:
            pdf_path: Path to the PDF file
            
        Returns:
            Dictionary mapping page numbers (1-based) to image file paths
        """
        page_images = {}
        
        try:
            pdf_document = fitz.open(pdf_path)
            total_pages = len(pdf_document)
            
            for page_num in range(total_pages):
                try:
                    page = pdf_document[page_num]
                    
                    mat = fitz.Matrix(400/72, 400/72)
                    pix = page.get_pixmap(matrix=mat)
                    
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    
                    page_number = page_num + 1
                    image_filename = f"page_{page_number}.png"
                    image_path = self.images_dir / image_filename
                    img.save(image_path, "PNG")
                    
                    page_images[page_number] = str(image_path)
                    
                    if (page_number) % 10 == 0:
                        logger.info(f"Extracted {page_number}/{total_pages} page images")
                        
                except Exception as e:
                    logger.error(f"Error extracting image for page {page_num + 1}: {str(e)}")
                    continue
            
            pdf_document.close()
            return page_images
            
        except Exception as e:
            logger.error(f"Error extracting page images: {str(e)}")
            raise
    
    def create_chunks(self, pages_text: List[Tuple[int, str]], page_images: Dict[int, str] = None) -> List[DocumentChunk]:
        """
        Create overlapping chunks from page texts while maintaining page references.
        
        Strategy:
        - Create chunks within page boundaries when possible
        - For long pages, split into multiple chunks
        - Preserve context with overlapping text
        - Track accurate page numbers for each chunk
        - Attach page image paths for multimodal generation
        
        Args:
            pages_text: List of (page_number, text) tuples
            page_images: Dictionary mapping page numbers to image paths
            
        Returns:
            List of DocumentChunk objects
        """
        chunks = []
        chunk_counter = 0
        page_images = page_images or {}
        
        for page_num, page_text in pages_text:
            image_path = page_images.get(page_num)
            
            # If page fits in one chunk, keep it intact
            if len(page_text) <= self.chunk_size:
                chunk = DocumentChunk(
                    text=page_text,
                    page_number=page_num,
                    chunk_id=f"chunk_{chunk_counter}",
                    metadata={
                        "page": page_num,
                        "source": "boeing_737_manual"
                    },
                    image_path=image_path
                )
                chunks.append(chunk)
                chunk_counter += 1
            else:
                # Split long pages into multiple chunks with overlap
                page_chunks = self._split_text_into_chunks(page_text, page_num)
                for chunk_text in page_chunks:
                    chunk = DocumentChunk(
                        text=chunk_text,
                        page_number=page_num,
                        chunk_id=f"chunk_{chunk_counter}",
                        metadata={
                            "page": page_num,
                            "source": "boeing_737_manual"
                        },
                        image_path=image_path 
                    )
                    chunks.append(chunk)
                    chunk_counter += 1
        
        return chunks
    
    def _split_text_into_chunks(self, text: str, page_num: int) -> List[str]:
        """
        Split long text into overlapping chunks.
        
        Args:
            text: Text to split
            page_num: Page number for logging
            
        Returns:
            List of text chunks
        """
        chunks = []
        start = 0
        text_length = len(text)
        
        while start < text_length:
            end = start + self.chunk_size
            
            if end < text_length:
                sentence_end = max(
                    text.rfind('. ', start, end),
                    text.rfind('? ', start, end),
                    text.rfind('! ', start, end),
                    text.rfind('\n', start, end)
                )
                
                if sentence_end > start:
                    end = sentence_end + 1
                else:
                    space_pos = text.rfind(' ', start, end)
                    if space_pos > start:
                        end = space_pos
            
            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append(chunk_text)
            
            start = end - self.chunk_overlap
            
            if start <= 0 or start >= text_length:
                break
        
        return chunks
    
    def process_document(self, pdf_path: str, extract_images: bool = True) -> List[DocumentChunk]:
        """
        Main method to process a PDF document and create chunks.
        
        Args:
            pdf_path: Path to the PDF file
            extract_images: Whether to extract page images for multimodal generation
            
        Returns:
            List of DocumentChunk objects ready for embedding
        """
        
        if not Path(pdf_path).exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        # Extract text from PDF
        pages_text = self.extract_text_from_pdf(pdf_path)
        
        # Extract page images if requested
        page_images = {}
        if extract_images:
            page_images = self.extract_page_images(pdf_path)
        
        # Create chunks with image paths
        chunks = self.create_chunks(pages_text, page_images)
        
        logger.info(f"Document processing complete: {len(chunks)} chunks created")
        return chunks


def process_pdf_document(pdf_path: str, chunk_size: int = 800, chunk_overlap: int = 200, extract_images: bool = True) -> List[DocumentChunk]:
    """
    Convenience function to process a PDF document.
    
    Args:
        pdf_path: Path to the PDF file
        chunk_size: Target size for each text chunk
        chunk_overlap: Number of characters to overlap between chunks
        extract_images: Whether to extract page images for multimodal generation
        
    Returns:
        List of DocumentChunk objects
    """
    processor = DocumentProcessor(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return processor.process_document(pdf_path, extract_images=extract_images)


