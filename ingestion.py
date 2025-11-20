import re
import chromadb
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4
import pymupdf4llm
from datetime import datetime
from langchain_huggingface import HuggingFaceEmbeddings
from src.configuration import settings

class FinancialDocumentIngestion:
    """
    Ingest financial documents (annual and quarterly reports) into ChromaDB
    with metadata filtering for quarters and years.
    """
    
    # Quarter mapping based on your specification
    QUARTER_MAP = {
        'Jan': 'Q4', 'January': 'Q4',
        'Feb': 'Q4', 'February': 'Q4',
        'Mar': 'Q4', 'March': 'Q4',
        'Apr': 'Q1', 'April': 'Q1',
        'May': 'Q1',
        'Jun': 'Q1', 'June': 'Q1',
        'Jul': 'Q2', 'July': 'Q2',
        'Aug': 'Q2', 'August': 'Q2',
        'Sep': 'Q2', 'September': 'Q2',
        'Oct': 'Q3', 'October': 'Q3',
        'Nov': 'Q3', 'November': 'Q3',
        'Dec': 'Q3', 'December': 'Q3'
    }
    
    MONTH_NUM_MAP = {
        'Jan': 1, 'January': 1,
        'Feb': 2, 'February': 2,
        'Mar': 3, 'March': 3,
        'Apr': 4, 'April': 4,
        'May': 5,
        'Jun': 6, 'June': 6,
        'Jul': 7, 'July': 7,
        'Aug': 8, 'August': 8,
        'Sep': 9, 'September': 9,
        'Oct': 10, 'October': 10,
        'Nov': 11, 'November': 11,
        'Dec': 12, 'December': 12
    }
    
    def __init__(self, chroma_db_path: str = "./chroma_financial_db"):
        """
        Initialize the Financial Document Ingestion system.
        
        Args:
            chroma_db_path: Path to store ChromaDB data
        """
        self.chroma_db_path = Path(chroma_db_path)
        self.chroma_db_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize ChromaDB client
        self.client = chromadb.PersistentClient(
            path=str(self.chroma_db_path),
        )

        # Create collections with metadata
        self.annual_collection = self.client.get_or_create_collection(
            name=settings.annual_collection_name,
            metadata={
                "description": "Annual financial reports with yearly metadata"
            },
        )
        
        self.quarterly_collection = self.client.get_or_create_collection(
            name=settings.quarterly_collection_name,
            metadata={
                "description": "Quarterly financial reports with quarter and year metadata"
            },
        )
        
        self.conference_meet_ppt_collection = self.client.get_or_create_collection(
            name=settings.conference_meet_ppt_collection_name,
            metadata={
                "description": "Conference meeting presentations (ppt converted to pdf) with month and year metadata"
            },
        )

        self.conference_meet_transcript_collection = self.client.get_or_create_collection(
            name=settings.conference_meet_transcript_collection_name,
            metadata={
                "description": "Conference meeting transcripts with month and year metadata"
            },
        )

        self.embeddings = HuggingFaceEmbeddings(
            model_name=settings.embedding_model_name,
            model_kwargs={"device": settings.embedding_model_device},
            cache_folder=settings.embedding_model_cache_folder
        )
        
        print(f"✓ Initialized ChromaDB at: {self.chroma_db_path}")
        print(f"✓ Collections created: {settings.annual_collection_name}, {settings.quarterly_collection_name}, {settings.conference_meet_ppt_collection_name}, {settings.conference_meet_transcript_collection_name}")
    
    def parse_annual_filename(self, filename: str) -> Optional[Dict]:
        """
        Parse annual report filename to extract year.
        Example: "Financial Year 2022.pdf" -> {"year": 2022}
        """
        pattern = r"Financial Year (\d{4})"
        match = re.search(pattern, filename)
        
        if match:
            year = int(match.group(1))
            return {
                "year": year,
                "report_type": "annual",
                "fiscal_year": year
            }
        return None
    
    def parse_quarterly_filename(self, filename: str) -> Optional[Dict]:
        """
        Parse quarterly report filename to extract month and year.
        Example: "Dec 2022.pdf" -> {"month": "Dec", "year": 2022, "quarter": "Q3"}
        """
        pattern = r"(\w{3,9})\s+(\d{4})"
        match = re.search(pattern, filename)
        
        if match:
            month_str = match.group(1)
            year = int(match.group(2))
            
            # Get quarter from month
            quarter = self.QUARTER_MAP.get(month_str)
            month_num = self.MONTH_NUM_MAP.get(month_str)
            
            if quarter and month_num:
                return {
                    "year": year,
                    "quarter": quarter,
                    "month": month_str,
                    "month_num": month_num,
                    "report_type": "quarterly"
                }
        return None
    
    def parse_conference_filename(self, filename: str) -> Optional[Dict]:
        """
        Parse conference meeting filename to extract month and year.
        Example: "Apr 2023.pdf" -> {"month": "Apr", "year": 2023, "month_num": 4}
        """
        pattern = r"(\w{3,9})\s+(\d{4})"
        match = re.search(pattern, filename)

        if match:
            month_str = match.group(1)
            year = int(match.group(2))
            quarter = self.QUARTER_MAP.get(month_str)
            month_num = self.MONTH_NUM_MAP.get(month_str)
            if month_num:
                return {
                    "year": year,
                    "quarter": quarter,
                    "month": month_str,
                    "month_num": month_num,
                    "report_type": "conference_meet"
                }
        return None

    def ingest_conference_meet_ppt(self, reports_dir: str):
        """
        Ingest conference meeting ppt (converted to pdf) documents into ChromaDB.

        Args:
            reports_dir: Path to conference meeting ppt reports directory
        """
        reports_path = Path(reports_dir)

        if not reports_path.exists():
            print(f"Directory not found: {reports_dir}")
            return

        pdf_files = list(reports_path.glob("*.pdf"))
        print(f"\nProcessing {len(pdf_files)} conference meet ppt reports...")

        for pdf_file in pdf_files:
            print(f"  Processing: {pdf_file.name}")

            file_metadata = self.parse_conference_filename(pdf_file.name)

            if not file_metadata:
                print(f"  ⚠️  Could not parse filename: {pdf_file.name}")
                continue

            page_contents = self.extract_pdf_content(pdf_file)

            if not page_contents:
                print(f"  ⚠️  No content extracted from: {pdf_file.name}")
                continue

            documents = []
            metadatas = []
            ids = []

            for page_data in page_contents:
                doc_id = f"conference_ppt_{file_metadata['year']}_{file_metadata['month']}_page_{page_data['page_number']}_{uuid4().hex[:8]}"

                metadata = {
                    "filename": pdf_file.name,
                    "file_path": str(pdf_file),
                    "year": file_metadata["year"],
                    "month": file_metadata["month"],
                    "month_num": file_metadata["month_num"],
                    "quarter": file_metadata["quarter"],
                    "report_type": "conference_meet_ppt",
                    "page_number": page_data["page_number"],
                    "has_tables": page_data["has_tables"],
                    "total_pages": len(page_contents),
                    "ingestion_date": datetime.now().isoformat()
                }

                documents.append(page_data["content"])
                metadatas.append(metadata)
                ids.append(doc_id)

            vectors = self._embed_texts(texts=documents)
            try:
                self.conference_meet_ppt_collection.add(
                    documents=documents,
                    metadatas=metadatas,
                    ids=ids,
                    embeddings=vectors,
                )
                print(f"  ✓ Ingested {len(documents)} pages from {pdf_file.name}")

            except Exception as e:
                print(f"  ✗ Error ingesting {pdf_file.name}: {e}")

    def ingest_conference_meet_transcript(self, reports_dir: str):
        """
        Ingest conference meeting transcript documents into ChromaDB.

        Args:
            reports_dir: Path to conference meeting transcript reports directory
        """
        reports_path = Path(reports_dir)

        if not reports_path.exists():
            print(f"Directory not found: {reports_dir}")
            return

        pdf_files = list(reports_path.glob("*.pdf"))
        print(f"\n🗒️ Processing {len(pdf_files)} conference meet transcript reports...")

        for pdf_file in pdf_files:
            print(f"  Processing: {pdf_file.name}")

            file_metadata = self.parse_conference_filename(pdf_file.name)

            if not file_metadata:
                print(f"  ⚠️  Could not parse filename: {pdf_file.name}")
                continue

            page_contents = self.extract_pdf_content(pdf_file)

            if not page_contents:
                print(f"  ⚠️  No content extracted from: {pdf_file.name}")
                continue

            documents = []
            metadatas = []
            ids = []

            for page_data in page_contents:
                doc_id = f"conference_transcript_{file_metadata['year']}_{file_metadata['month']}_page_{page_data['page_number']}_{uuid4().hex[:8]}"

                metadata = {
                    "filename": pdf_file.name,
                    "file_path": str(pdf_file),
                    "year": file_metadata["year"],
                    "month": file_metadata["month"],
                    "month_num": file_metadata["month_num"],
                    "report_type": "conference_meet_transcript",
                    "page_number": page_data["page_number"],
                    "has_tables": page_data["has_tables"],
                    "total_pages": len(page_contents),
                    "ingestion_date": datetime.now().isoformat()
                }

                documents.append(page_data["content"])
                metadatas.append(metadata)
                ids.append(doc_id)

            vectors = self._embed_texts(texts=documents)
            try:
                self.conference_meet_transcript_collection.add(
                    documents=documents,
                    metadatas=metadatas,
                    ids=ids,
                    embeddings=vectors,
                )
                print(f"  ✓ Ingested {len(documents)} pages from {pdf_file.name}")

            except Exception as e:
                print(f"  ✗ Error ingesting {pdf_file.name}: {e}")

    def extract_pdf_content(self, pdf_path: Path) -> List[Dict]:
        """
        Extract text and tables from PDF, skipping images.
        Returns list of page documents with content.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            List of dictionaries containing page content
        """
        try:
            pdf_docs = pymupdf4llm.to_markdown(
                doc=str(pdf_path),
                write_images=False,  # Skip saving images
                embed_images=False,  # Skip embedding images
                force_text=True,     # Force text extraction
                page_chunks=True,    # One document per page
                show_progress=False
            )
            
            page_contents = []
            for page_idx, doc in enumerate(pdf_docs, start=1):
                text = doc.get("text", "").strip()
                
                if not text:
                    continue
                
                page_contents.append({
                    "page_number": page_idx,
                    "content": text,
                    "has_tables": "---|---" in text or "|" in text  # Simple table detection
                })
            
            return page_contents
        
        except Exception as e:
            print(f"Error extracting content from {pdf_path.name}: {e}")
            return []
    
    def _embed_texts(self, texts: List[str], batch_size: int = 50) -> List[List[float]]:
        """
        Embed a list of texts using OpenAIEmbeddings and return vectors for Chroma .add(embeddings=...).
        """
        vectors: List[List[float]] = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            vectors.extend(self.embeddings.embed_documents(batch))
        return vectors

    def ingest_annual_reports(self, reports_dir: str):
        """
        Ingest annual reports into ChromaDB.
        
        Args:
            reports_dir: Path to annual reports directory
        """
        reports_path = Path(reports_dir)
        
        if not reports_path.exists():
            print(f"Directory not found: {reports_dir}")
            return
        
        pdf_files = list(reports_path.glob("*.pdf"))
        print(f"\n📊 Processing {len(pdf_files)} annual reports...")
        
        for pdf_file in pdf_files:
            print(f"  Processing: {pdf_file.name}")
            
            # Parse filename for metadata
            file_metadata = self.parse_annual_filename(pdf_file.name)
            
            if not file_metadata:
                print(f"  ⚠️  Could not parse filename: {pdf_file.name}")
                continue
            
            # Extract content from PDF
            page_contents = self.extract_pdf_content(pdf_file)
            
            if not page_contents:
                print(f"  ⚠️  No content extracted from: {pdf_file.name}")
                continue
            
            # Prepare data for ChromaDB
            documents = []
            metadatas = []
            ids = []
            
            for page_data in page_contents:
                doc_id = f"annual_{file_metadata['year']}_page_{page_data['page_number']}_{uuid4().hex[:8]}"
                
                metadata = {
                    "filename": pdf_file.name,
                    "file_path": str(pdf_file),
                    "year": file_metadata["year"],
                    "fiscal_year": file_metadata["fiscal_year"],
                    "report_type": "annual",
                    "page_number": page_data["page_number"],
                    "has_tables": page_data["has_tables"],
                    "total_pages": len(page_contents),
                    "ingestion_date": datetime.now().isoformat()
                }
                
                documents.append(page_data["content"])
                metadatas.append(metadata)
                ids.append(doc_id)
            
            vectors = self._embed_texts(texts = documents)
            try:
                for i in range(0, len(documents), 50):
                    batch = documents[i:i + 50]
                    batch_vectors = vectors[i:i + 50]
                    self.annual_collection.add(
                        documents=batch,
                        metadatas=metadatas[i:i + 50],
                        ids=ids[i:i + 50],
                        embeddings=batch_vectors
                    )
                print(f"  ✓ Ingested {len(documents)} pages from {pdf_file.name}")
            
            except Exception as e:
                print(f"  ✗ Error ingesting {pdf_file.name}: {e}")
    
    def ingest_quarterly_reports(self, reports_dir: str):
        """
        Ingest quarterly reports into ChromaDB.
        
        Args:
            reports_dir: Path to quarterly reports directory
        """
        reports_path = Path(reports_dir)
        
        if not reports_path.exists():
            print(f"Directory not found: {reports_dir}")
            return
        
        pdf_files = list(reports_path.glob("*.pdf"))
        print(f"\n📈 Processing {len(pdf_files)} quarterly reports...")
        
        for pdf_file in pdf_files:
            print(f"  Processing: {pdf_file.name}")
            
            # Parse filename for metadata
            file_metadata = self.parse_quarterly_filename(pdf_file.name)
            
            if not file_metadata:
                print(f"  ⚠️  Could not parse filename: {pdf_file.name}")
                continue
            
            # Extract content from PDF
            page_contents = self.extract_pdf_content(pdf_file)
            
            if not page_contents:
                print(f"  ⚠️  No content extracted from: {pdf_file.name}")
                continue
            
            # Prepare data for ChromaDB
            documents = []
            metadatas = []
            ids = []
            
            for page_data in page_contents:
                doc_id = f"quarterly_{file_metadata['year']}_{file_metadata['quarter']}_page_{page_data['page_number']}_{uuid4().hex[:8]}"
                
                metadata = {
                    "filename": pdf_file.name,
                    "file_path": str(pdf_file),
                    "year": file_metadata["year"],
                    "quarter": file_metadata["quarter"],
                    "month": file_metadata["month"],
                    "month_num": file_metadata["month_num"],
                    "report_type": "quarterly",
                    "page_number": page_data["page_number"],
                    "has_tables": page_data["has_tables"],
                    "total_pages": len(page_contents),
                    "ingestion_date": datetime.now().isoformat()
                }
                
                documents.append(page_data["content"])
                metadatas.append(metadata)
                ids.append(doc_id)
            
            vectors = self._embed_texts(texts = documents)
            try:
                self.quarterly_collection.add(
                    documents=documents,
                    metadatas=metadatas,
                    ids=ids,
                    embeddings=vectors
                )
                print(f"  ✓ Ingested {len(documents)} pages from {pdf_file.name}")
            
            except Exception as e:
                print(f"  ✗ Error ingesting {pdf_file.name}: {e}")
    
    def get_collection_stats(self):
        """Display statistics about the collections including new ones."""
        annual_count = self.annual_collection.count()
        quarterly_count = self.quarterly_collection.count()
        ppt_count = self.conference_meet_ppt_collection.count()
        transcript_count = self.conference_meet_transcript_collection.count()

        print("\n" + "="*70)
        print("📊 COLLECTION STATISTICS")
        print("="*70)
        print(f"Annual Reports:             {annual_count} documents")
        print(f"Quarterly Reports:          {quarterly_count} documents")
        print(f"Conference Meet PPT:        {ppt_count} documents")
        print(f"Conference Meet Transcript: {transcript_count} documents")
        print(f"Total Documents:            {annual_count + quarterly_count + ppt_count + transcript_count}")
        print("="*70)


def main():
    """
    Main execution function to ingest financial documents.
    """
    # Initialize the ingestion system
    ingestion = FinancialDocumentIngestion(
        chroma_db_path=settings.chroma_db_path
    )
        
    # Base directory
    base_dir = settings.documents_dir

    # Ingest annual reports
    ingestion.ingest_annual_reports(f"{base_dir}/{settings.annual_collection_name}")

    # Ingest quarterly reports
    ingestion.ingest_quarterly_reports(f"{base_dir}/{settings.quarterly_collection_name}")

    # Ingest conference meeting ppt reports
    ingestion.ingest_conference_meet_ppt(f"{base_dir}/{settings.conference_meet_ppt_collection_name}")

    # Ingest conference meeting transcript reports
    ingestion.ingest_conference_meet_transcript(f"{base_dir}/{settings.conference_meet_transcript_collection_name}")

    # Display stats
    ingestion.get_collection_stats()

    
    print("\n✅ Ingestion complete!")
    print(f"📁 ChromaDB stored at: {settings.chroma_db_path}")


if __name__ == "__main__":
    main()