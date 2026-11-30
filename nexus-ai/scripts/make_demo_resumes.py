"""Write the 35 synthetic demo resumes (DOCX + PDF) and the sample job description to ./demo_data for manual upload."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))
from app.demo import generate as g

out = pathlib.Path("demo_data"); out.mkdir(exist_ok=True)
for name, data in g.generate(35):
    (out / name).write_bytes(data)
(out / "job_description.txt").write_text(g.JD_SAMPLE)
print(f"Wrote {len(list(out.iterdir()))} files to {out.resolve()}")
