"""Integration test for the public Video-to-motion CLI (requires ffmpeg/ffprobe)."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


MEASURE = Path(__file__).resolve().parents[1] / "scripts" / "measure.py"


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires ffmpeg and ffprobe")
class MeasureTests(unittest.TestCase):
    def test_reusing_output_does_not_include_previous_shots(self):
        # 12 and 9 shots both occupy a two-row, eight-column contact sheet.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "blueprint"
            legacy = output / "shots"
            legacy.mkdir(parents=True)
            first = root / "long.mp4"
            second = root / "short.mp4"
            self.make_video(first, 12, ((255, 255, 255), (0, 0, 0)))
            self.make_video(second, 9, ((255, 255, 0), (0, 0, 180)))
            self.measure(first, output)
            self.assertEqual(len(self.shots(output)), 12)
            self.assertGreater(min(self.cell(output, 11)), 200)

            # Seed the layout used by older versions. Files that predate this run
            # must neither contaminate the sheet nor be deleted by the CLI.
            seed = root / "legacy.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(first), "-frames:v", "1",
                            str(seed)], check=True)
            for i in range(1, 13):
                path = legacy / f"{i:04d}.jpg"
                if not path.exists():
                    shutil.copyfile(seed, path)
            self.measure(second, output)
            self.assertEqual(len(self.shots(output)), 9)
            red, green, blue = self.cell(output, 9)
            self.assertGreater(min(red, green), 200)
            self.assertLess(blue, 30)
            for i in range(10, 17):
                self.assertLess(max(self.cell(output, i)), 10, f"unexpected image in cell {i}")
            self.assertTrue((legacy / "0011.jpg").is_file())
            self.assertFalse(list(output.glob(".shots-*")))

    @staticmethod
    def make_video(path, n, colors):
        # One second per color. RGB input creates strong, deterministic scene cuts.
        w, h, rate = 120, 160, 10
        frames = b"".join(bytes(colors[i % 2]) * (w * h * rate) for i in range(n))
        subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                        "-s", f"{w}x{h}", "-r", str(rate), "-i", "-", "-c:v", "mpeg4",
                        "-pix_fmt", "yuv420p", str(path)], input=frames, check=True)

    @staticmethod
    def measure(source, output):
        subprocess.run([sys.executable, str(MEASURE), str(source), "--out", str(output)],
                       capture_output=True, text=True, check=True)

    @staticmethod
    def shots(output):
        return json.loads((output / "blueprint.json").read_text(encoding="utf-8"))["shots"]

    @staticmethod
    def cell(output, i):
        row, col = divmod(i - 1, 8)
        x, y = col * 244 + 120, row * 324 + 160
        rgb = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(output / "shots.jpg"),
                                       "-vf", f"crop=2:2:{x}:{y}", "-frames:v", "1",
                                       "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        return rgb[:3]


if __name__ == "__main__":
    unittest.main()
