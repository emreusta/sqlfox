import os
import tempfile

# Testler gerçek veritabanına ve modele dokunmaz.
os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["OLLAMA_BASE_URL"] = "http://127.0.0.1:9/v1"
