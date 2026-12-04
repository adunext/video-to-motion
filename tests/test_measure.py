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

    def test_blueprint_dimensions_follow_display_rotation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for width, height in [(160, 120), (120, 160)]:
                source = root / f"{width}x{height}.mp4"
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                                f"color=red:s={width}x{height}:d=1", "-c:v", "mpeg4",
                                str(source)], check=True)
                self.assertEqual(self.dimensions(source, root / "base"), (width, height))

            for angle, expected in [(90, (120, 160)), (-90, (120, 160)), (180, (160, 120))]:
                plain = str(root / "160x120.mp4")
                tagged = root / f"rotated-{angle}.mp4"
                self.rotate_video(plain, tagged, angle)
                probe = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                                 "-show_streams", "-of", "json", str(tagged)])
                stream = json.loads(probe)["streams"][0]
                rotations = [row["rotation"] for row in stream.get("side_data_list", []) if "rotation" in row]
                rotations.append(stream.get("tags", {}).get("rotate", "0"))
                self.assertTrue(any(float(value) % 360 == angle % 360 for value in rotations))
                with self.subTest(angle=angle):
                    self.assertEqual(self.dimensions(tagged, root / "tagged"), expected)

    def test_contact_sheet_fits_display_aspect_not_stored_pixels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            square, wide, rotated = (root / f"{name}.mp4"
                                     for name in ("square", "wide", "rotated"))
            for source, sar in [(square, "1/1"), (wide, "32/27")]:
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                                "color=red:s=720x480:r=1:d=1", "-vf",
                                f"drawbox=x=0:y=0:w=96:h=ih:color=yellow:t=fill,setsar={sar}",
                                "-c:v", "mpeg4", str(source)], check=True)
            self.rotate_video(wide, rotated, 90)
            for source, tile, dims in [(square, (240, 160), (720, 480)),
                                       (wide, (240, 135), (720, 480)),
                                       (rotated, (180, 320), (480, 720))]:
                with self.subTest(source=source.name):
                    output = root / "blueprint"
                    self.assertEqual(self.dimensions(source, output), dims)
                    self.assertEqual([(s["start"], s["end"]) for s in self.shots(output)], [(0, 1)])
                    rgb = subprocess.check_output(["ffmpeg", "-v", "error", "-i",
                                                   str(output / "shots.jpg"), "-frames:v", "1",
                                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
                    self.assertEqual(len(rgb), 240 * 320 * 3)

                    def pixel(x, y):
                        i = (y * 240 + x) * 3
                        return rgb[i:i + 3]

                    real_width = sum(pixel(x, 160)[0] > 160 for x in range(240))
                    real_height = sum(pixel(120, y)[0] > 160 for y in range(320))
                    self.assertLessEqual(abs(real_width - tile[0]), 2, (real_width, tile))
                    self.assertLessEqual(abs(real_height - tile[1]), 2, (real_height, tile))
                    if source == rotated:
                        # The yellow left edge rotates to the bottom.
                        self.assertGreater(pixel(120, 310)[1], 160)
                        self.assertLess(pixel(120, 10)[1], 40)

    def test_multitrack_geometry_cuts_and_thumbnails_use_first_video(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "tracks.mp4", root / "blueprint"
            # Put audio at stream index 0, so video ordinal zero is not absolute index zero.
            # The larger track has a deliberate scene change; the first video is solid red.
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=d=2",
                            "-f", "lavfi", "-i", "color=red:s=120x160:r=10:d=2",
                            "-f", "lavfi", "-i", "color=white:s=320x240:r=12:d=1",
                            "-f", "lavfi", "-i", "color=black:s=320x240:r=12:d=1",
                            "-filter_complex", "[2:v][3:v]concat=n=2:v=1:a=0[larger]",
                            "-map", "0:a", "-map", "1:v", "-map", "[larger]",
                            "-disposition:v:0", "0", "-disposition:v:1", "default",
                            "-c:a", "aac", "-c:v", "mpeg4", str(source)], check=True)
            self.measure(source, output)
            data = json.loads((output / "blueprint.json").read_text(encoding="utf-8"))
            video = data["source"]
            self.assertEqual((video["width"], video["height"], video["fps"]), (120, 160, 10))
            self.assertEqual(len(data["shots"]), 1)
            red, green, blue = self.cell(output, 1)
            self.assertGreater(red, 220)
            self.assertLess(max(green, blue), 30)

    def test_cover_art_is_not_a_measurable_video_track(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cover, source, output = root / "cover.jpg", root / "audio.m4a", root / "blueprint"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:s=320x240",
                            "-frames:v", "1", str(cover)], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=d=1",
                            "-i", str(cover), "-map", "0:a", "-map", "1:v", "-c:a", "aac",
                            "-c:v", "copy", "-disposition:v:0", "attached_pic", str(source)], check=True)
            result = subprocess.run([sys.executable, str(MEASURE), str(source), "--out", str(output)],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no video stream (excluding cover art)", result.stderr)
            self.assertFalse(output.exists())

    def test_single_held_frame_has_a_thumbnail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "held.mp4", root / "blueprint"
            self.make_video(source, 1, ((255, 0, 0),), rate=1)
            self.measure(source, output)
            self.assertEqual([(s["start"], s["end"]) for s in self.shots(output)], [(0, 1)])
            red, green, blue = self.cell(output, 1)
            self.assertGreater(red, 220)
            self.assertLess(max(green, blue), 30)

    def test_low_rate_tiles_follow_their_own_cut_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "held-cut.mp4", root / "blueprint"
            self.make_video(source, 2, ((255, 255, 255), (0, 0, 0)), rate=1)
            self.measure(source, output)
            self.assertEqual([(s["start"], s["end"]) for s in self.shots(output)],
                             [(0, 1), (1, 2)])
            self.assertGreater(min(self.cell(output, 1)), 220)
            self.assertLess(max(self.cell(output, 2)), 30)

    def rotate_video(self, source, tagged, angle):
        command = ["ffmpeg", "-v", "error", "-display_rotation", str(angle),
                   "-i", str(source), "-c", "copy", str(tagged)]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            if "Unrecognized option" not in result.stderr:
                self.fail(result.stderr)
            # Older FFmpeg releases wrote the display matrix via rotate metadata.
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(source), "-c", "copy",
                            "-metadata:s:v:0", f"rotate={angle}", str(tagged)], check=True)

    @classmethod
    def dimensions(cls, source, output):
        cls.measure(source, output)
        data = json.loads((output / "blueprint.json").read_text(encoding="utf-8"))["source"]
        return data["width"], data["height"]

    @staticmethod
    def make_video(path, n, colors, rate=10):
        # One second per color. RGB input creates strong, deterministic scene cuts.
        w, h = 120, 160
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
