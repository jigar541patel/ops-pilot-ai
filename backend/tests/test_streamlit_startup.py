from pathlib import Path
import subprocess
import sys


def test_streamlit_startup_without_project_on_pythonpath() -> None:
    app = Path(__file__).resolve().parents[2] / "frontend" / "app.py"
    # Isolate imports from pytest's path and previously loaded backend modules.
    subprocess.run(
        [sys.executable, "-I", "-c", """
import sys
from streamlit.testing.v1 import AppTest

app = AppTest.from_file(sys.argv[1]).run(timeout=30)
assert not app.exception, app.exception
assert app.chat_input
""", str(app)],
        check=True,
        timeout=45,
    )
