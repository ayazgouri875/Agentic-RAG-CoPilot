from pathlib import Path
import unittest

from app.services.ingestion import chunk_documents, load_file


class TestIngestion(unittest.TestCase):
    def test_load_and_chunk_markdown(self):
        sample = Path("data/sample_kb/company_it_handbook.md")
        self.assertTrue(sample.exists(), "Sample KB markdown file should exist")
        docs = load_file(sample)
        self.assertGreater(len(docs), 0)
        chunks = chunk_documents(docs)
        self.assertGreater(len(chunks), 0)
        for chunk in chunks:
            self.assertTrue(chunk.page_content.strip())


if __name__ == "__main__":
    unittest.main()
