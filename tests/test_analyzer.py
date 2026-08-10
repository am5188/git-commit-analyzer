import json, subprocess, tempfile
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from git_commit_analyzer import analyze

def test_basic_analysis():
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        subprocess.run(["git", "init", "-q", td], check=True)
        subprocess.run(["git", "-C", td, "config", "user.email", "t@t.co"], check=True)
        subprocess.run(["git", "-C", td, "config", "user.name", "Tester"], check=True)
        for i in range(3):
            (repo / "f.py").write_text(f"x = {i}\n")
            subprocess.run(["git", "-C", td, "add", "."], check=True)
            subprocess.run(["git", "-C", td, "commit", "-qm", f"commit {i}"], check=True)
        data = analyze(repo)
        assert data["total_commits"] == 3
        assert data["authors"].get("Tester") == 3
        assert data["file_hotspots"].get("f.py") == 3
        assert len(data["commits_by_date"]) >= 1
        assert len(data["recent_commits"]) == 3
        print("test_basic_analysis OK")

if __name__ == "__main__":
    test_basic_analysis()
