"""
Extractor de metadatos de papers academicos.
Extrae titulo, autores y fecha del contenido o metadatos del PDF.
"""

import re
import os
import shutil
from datetime import datetime
from typing import Dict, Optional, List
import fitz  # pymupdf
import pdfplumber


class MetadataExtractor:
    """Extrae metadatos de documentos PDF academicos."""
    
    # Palabras clave que indican secciones de autoria
    AUTHOR_KEYWORDS = [
        'author', 'authors', 'autor', 'autores', 'by',
        'written by', 'prepared by'
    ]
    
    # Palabras que NO son autores
    NON_AUTHOR_WORDS = [
        'abstract', 'introduction', 'keywords', 'key words',
        'doi', 'http', 'www', 'email', 'e-mail', 'university',
        'institute', 'department', 'college', 'school', 'journal',
        'published', 'copyright', 'received', 'revised', 'accepted'
    ]
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.filename = os.path.splitext(os.path.basename(pdf_path))[0]
        
    def extract_all(self) -> Dict[str, Optional[str]]:
        """Extrae todos los metadatos disponibles."""
        metadata = {
            'title': None,
            'authors': None,
            'date': None,
            'year': None,
            'doi': None,
            'source': 'unknown'
        }
        
        # 1. Intentar metadatos del PDF primero
        pdf_meta = self._extract_pdf_metadata()
        if pdf_meta['title']:
            metadata['title'] = self._clean_title(pdf_meta['title'])
        if pdf_meta['author']:
            metadata['authors'] = pdf_meta['author']
        if pdf_meta['date']:
            metadata['date'] = pdf_meta['date']
            metadata['year'] = pdf_meta['year']
            
        # 2. Si falta informacion, extraer del contenido
        if not metadata['title'] or not metadata['authors']:
            content_meta = self._extract_from_content()
            if not metadata['title'] and content_meta['title']:
                metadata['title'] = content_meta['title']
            if not metadata['authors'] and content_meta['authors']:
                metadata['authors'] = content_meta['authors']
            if not metadata['date'] and content_meta['date']:
                metadata['date'] = content_meta['date']
                metadata['year'] = content_meta['year']
                
        # 3. Extraer DOI si existe
        metadata['doi'] = self._extract_doi()
        
        # 4. Si aun no hay titulo, usar nombre de archivo
        if not metadata['title']:
            metadata['title'] = self._filename_to_title(self.filename)
            metadata['source'] = 'filename'
        else:
            metadata['source'] = 'content'
            
        # Limpiar y formatear
        metadata['title'] = self._clean_title(metadata['title'])
        metadata['authors'] = self._format_authors(metadata['authors'])
        
        return metadata
    
    def _extract_pdf_metadata(self) -> Dict:
        """Extrae metadatos embebidos del PDF."""
        result = {'title': None, 'author': None, 'date': None, 'year': None}
        try:
            with fitz.open(self.pdf_path) as doc:
                meta = doc.metadata
                if meta:
                    result['title'] = meta.get('title', '').strip() or None
                    result['author'] = meta.get('author', '').strip() or None
                    # Intentar parsear fecha de creacion
                    creation = meta.get('creationDate', '')
                    if creation:
                        try:
                            # Formato D:20230101120000
                            year_str = creation[2:6] if len(creation) > 6 else None
                            if year_str and year_str.isdigit():
                                result['year'] = year_str
                                result['date'] = year_str
                        except:
                            pass
        except Exception as e:
            print(f"  [!] Error leyendo metadatos PDF: {e}")
        return result
    
    def _extract_from_content(self) -> Dict:
        """Extrae metadatos analizando el contenido del PDF."""
        result = {'title': None, 'authors': None, 'date': None, 'year': None}
        
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                # Analizar primeras 2 paginas
                for page_num in range(min(2, len(pdf.pages))):
                    page = pdf.pages[page_num]
                    text = page.extract_text()
                    if not text:
                        continue
                        
                    lines = [l.strip() for l in text.split('\n') if l.strip()]
                    
                    # Extraer titulo (usualmente las primeras lineas, fuente grande)
                    if not result['title'] and lines:
                        title_candidate = self._find_title_in_lines(lines)
                        if title_candidate:
                            result['title'] = title_candidate
                    
                    # Extraer autores
                    if not result['authors']:
                        authors = self._find_authors_in_lines(lines)
                        if authors:
                            result['authors'] = authors
                    
                    # Extraer fecha/año
                    if not result['year']:
                        year = self._find_date_in_text(text)
                        if year:
                            result['year'] = year
                            result['date'] = year
                            
        except Exception as e:
            print(f"  [!] Error extrayendo contenido: {e}")
            
        return result
    
    def _find_title_in_lines(self, lines: List[str]) -> Optional[str]:
        """Encuentra el titulo entre las primeras lineas."""
        if not lines:
            return None
            
        # Ignorar lineas muy cortas o que contengan palabras no-titulo
        skip_patterns = [
            r'^\d+$',  # Solo numeros
            r'^(doi|http|www|email|abstract|keywords)',  # Palabras funcionales
            r'^\d{4}$',  # Solo año
        ]
        
        candidates = []
        for i, line in enumerate(lines[:8]):  # Revisar primeras 8 lineas
            # Saltar lineas no validas
            if len(line) < 10 or len(line) > 200:
                continue
                
            skip = False
            for pattern in skip_patterns:
                if re.match(pattern, line, re.IGNORECASE):
                    skip = True
                    break
            if skip:
                continue
                
            # Verificar que no contenga palabras de no-autor
            lower = line.lower()
            if any(w in lower for w in ['university', 'institute', 'department', 
                                         'journal', 'vol.', 'volume', 'pp.', 'pages']):
                continue
                
            candidates.append((i, line))
        
        # El titulo suele estar en las primeras lineas, ser largo y no contener comas multiples
        if candidates:
            # Preferir la linea mas temprana que parezca un titulo
            for idx, candidate in candidates:
                # Un titulo tipicamente no tiene muchas comas ni parentesis
                comma_count = candidate.count(',')
                paren_count = candidate.count('(') + candidate.count(')')
                if comma_count <= 3 and paren_count <= 2:
                    return candidate
                    
            # Fallback: primera candidata
            return candidates[0][1]
            
        return None
    
    def _find_authors_in_lines(self, lines: List[str]) -> Optional[str]:
        """Encuentra los autores en las lineas de texto."""
        for line in lines:
            line_lower = line.lower()
            
            # Buscar lineas que contengan patrones de autor
            # Patrones comunes: "John Smith", "J. Smith", "Smith, J."
            author_pattern = r'([A-Z][a-z]+\s+[A-Z][a-zA-Z\-\.]+(?:,\s*|\s+and\s+|$))+'  
            
            # Verificar si la linea parece lista de autores
            has_author_structure = (
                re.search(r'[A-Z][a-z]+,\s*[A-Z]\.', line) or  # Apellido, N.
                re.search(r'[A-Z]\.\s+[A-Z][a-z]+', line) or   # N. Apellido
                re.search(r'[A-Z][a-z]+\s+[A-Z][a-z]+', line)  # Nombre Apellido
            )
            
            # Verificar que NO sea una palabra clave prohibida
            is_valid = True
            for non_author in self.NON_AUTHOR_WORDS:
                if non_author in line_lower:
                    is_valid = False
                    break
                    
            # Rechazar lineas muy largas (probablemente no son autores)
            if len(line) > 150:
                is_valid = False
                
            if has_author_structure and is_valid and len(line) > 5:
                # Limpiar y retornar
                cleaned = re.sub(r'\d+', '', line).strip(' ,;')
                if len(cleaned) > 3:
                    return cleaned
                    
        return None
    
    def _find_date_in_text(self, text: str) -> Optional[str]:
        """Busca fechas o anos en el texto."""
        # Buscar patrones de año (4 digitos entre 1990-2026)
        year_pattern = r'\b(19[9]\d|20[0-2]\d)\b'
        matches = re.findall(year_pattern, text)
        if matches:
            # Retornar el año mas reciente que tenga sentido
            valid_years = [int(y) for y in matches if 1990 <= int(y) <= 2026]
            if valid_years:
                return str(max(valid_years))
        return None
    
    def _extract_doi(self) -> Optional[str]:
        """Extrae el DOI del documento."""
        try:
            with fitz.open(self.pdf_path) as doc:
                for page in doc[:2]:  # Primeras 2 paginas
                    text = page.get_text()
                    doi_match = re.search(r'10\.\d{4,}/[^\s\)]+', text)
                    if doi_match:
                        return doi_match.group(0)
        except:
            pass
        return None
    
    def _clean_title(self, title: str) -> str:
        """Limpia y formatea el titulo."""
        if not title:
            return "Unknown Title"
        # Eliminar saltos de linea extras
        title = ' '.join(title.split())
        # Eliminar caracteres no validos para nombre de archivo
        title = re.sub(r'[<>:"/\\|?*]', '', title)
        # Limitar longitud
        if len(title) > 120:
            title = title[:120] + '...'
        return title.strip()
    
    def _format_authors(self, authors: Optional[str]) -> Optional[str]:
        """Formatea la lista de autores."""
        if not authors:
            return None
        # Limpiar
        authors = ' '.join(authors.split())
        # Limitar longitud
        if len(authors) > 100:
            # Solo primer autor + et al.
            parts = [p.strip() for p in authors.split(',') if p.strip()]
            if len(parts) > 1:
                authors = parts[0] + ' et al.'
            else:
                authors = authors[:100]
        return authors
    
    def _filename_to_title(self, filename: str) -> str:
        """Convierte el nombre de archivo en un titulo aproximado."""
        # Reemplazar guiones y guiones bajos por espacios
        title = filename.replace('_', ' ').replace('-', ' ')
        # Eliminar numeros al inicio
        title = re.sub(r'^\d+\s*', '', title)
        # Capitalizar palabras
        title = title.title()
        return title.strip() or "Untitled Document"
    
    def generate_filename(self, metadata: Dict) -> str:
        """Genera un nombre de archivo basado en los metadatos."""
        parts = []
        
        # Autor (primer apellido o "Unknown")
        if metadata['authors']:
            first_author = metadata['authors'].split(',')[0].split()[-1]
            parts.append(first_author)
        else:
            parts.append("Unknown")
        
        # Año
        if metadata['year']:
            parts.append(f"({metadata['year']})")
        else:
            parts.append("(NoDate)")
        
        # Titulo (abreviado)
        title = metadata['title'] or "Untitled"
        # Abreviar titulo largo
        words = title.split()
        if len(words) > 8:
            title = ' '.join(words[:8]) + '...'
        parts.append(title)
        
        # Unir y sanitizar
        filename = ' - '.join(parts)
        filename = re.sub(r'[<>:"/\\|?*]', '', filename)
        return filename[:150]  # Limitar longitud
    
    def rename(self, output_dir: str, index: int = None) -> Dict:
        """
        Rename the original PDF based on extracted metadata.
        
        The PDF content is copied unchanged; only the file name changes.
        Returns a dict with the new path and metadata.
        """
        metadata = self.extract_all()
        new_filename = self.generate_filename(metadata) + ".pdf"
        new_path = os.path.join(output_dir, new_filename)
        
        # Avoid overwriting existing files
        counter = 1
        original_path = new_path
        while os.path.exists(new_path):
            base, ext = os.path.splitext(original_path)
            new_path = f"{base}_{counter}{ext}"
            counter += 1
        
        shutil.copy2(self.pdf_path, new_path)
        
        return {
            'index': index,
            'original_path': self.pdf_path,
            'renamed_path': new_path,
            'filename': os.path.basename(new_path),
            **metadata
        }
