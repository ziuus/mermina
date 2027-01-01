import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image, ImageDraw

ROOT=Path(os.environ.get("SOURCE_ROOT",".")).resolve()
SCRIPT=ROOT/"aesthetic/conky-clocks/scripts/get_accent.py"

def run(path=None):
    command=[sys.executable,"-I","-B",str(SCRIPT)]
    if path is not None: command.append(str(path))
    result=subprocess.run(command,capture_output=True,text=True,check=True,timeout=10)
    text=result.stdout.strip()
    assert len(text)==6 and all(c in "0123456789ABCDEF" for c in text),repr(result.stdout)
    return text

class AccentRegression(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path.cwd(),prefix="fictional-wallpaper-")
        self.folder=Path(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()
    def image(self,img):
        path=self.folder/"sample.png"
        img.save(path)
        return run(path)
    def test_solid_vibrant_color(self):
        self.assertEqual(self.image(Image.new("RGB",(100,100),(60,130,180))),"3C82B4")
    def test_dominant_blue_beats_bright_minor_red_highlight(self):
        img=Image.new("RGB",(100,100),(60,130,180))
        ImageDraw.Draw(img).rectangle((0,0,9,99),fill=(255,0,0))
        self.assertEqual(self.image(img),"3C82B4")
    def test_sub_two_percent_chromatic_noise_does_not_dominate_neutral_wallpaper(self):
        img=Image.new("RGB",(100,100),(130,130,130))
        ImageDraw.Draw(img).rectangle((0,0,4,4),fill=(255,0,255))
        self.assertEqual(self.image(img),"828282")
    def test_transparent_hidden_color_does_not_override_visible_accent(self):
        img=Image.new("RGBA",(100,100),(255,0,255,0))
        ImageDraw.Draw(img).rectangle((25,25,74,74),fill=(60,130,180,255))
        self.assertEqual(self.image(img),"3C82B4")
    def test_fully_transparent_falls_back(self):
        self.assertEqual(self.image(Image.new("RGBA",(100,100),(255,0,0,0))),"22D3EE")
    def test_dark_only_falls_back_to_bright_default(self):
        self.assertEqual(self.image(Image.new("RGB",(100,100),(8,8,8))),"22D3EE")
    def test_neutral_fallback_ignores_tiny_white_spec(self):
        img=Image.new("RGB",(100,100),(145,145,145))
        ImageDraw.Draw(img).rectangle((0,0,3,3),fill=(255,255,255))
        self.assertEqual(self.image(img),"919191")
    def test_equal_area_prefers_more_vibrant_region(self):
        img=Image.new("RGB",(100,100),(60,130,180))
        ImageDraw.Draw(img).rectangle((0,0,49,99),fill=(0,255,0))
        self.assertEqual(self.image(img),"00FF00")
    def test_thumbnail_preserves_dominant_color_in_large_image(self):
        img=Image.new("RGB",(2000,1000),(60,130,180))
        ImageDraw.Draw(img).rectangle((0,0,199,999),fill=(255,0,0))
        result=self.image(img)
        channels=tuple(int(result[i:i+2],16) for i in (0,2,4))
        self.assertLess(sum(abs(a-b) for a,b in zip(channels,(60,130,180))),25)
    def test_invalid_input_and_missing_file_have_exact_fallback(self):
        bad=self.folder/"broken.png"
        bad.write_text("not an image")
        self.assertEqual(run(bad),"22D3EE")
        self.assertEqual(run(self.folder/"absent.png"),"22D3EE")
        self.assertEqual(run(),"22D3EE")

if __name__=="__main__":
    unittest.main(verbosity=2)
